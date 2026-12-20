"""Optional CUDA replay for Qwen3-TTS's fixed sequence of residual codebooks.

Only the 15 greedy predictions *within* a frame have fixed shapes. The outer
talker, stop condition, waveform decoder and interruption remain dynamic.
Each service has one model slot. No input or generated audio is serialized.
"""
from contextlib import contextmanager
import logging
from types import SimpleNamespace


def compatible(example, steps, args, kwargs):
    allowed = {'inputs_embeds', 'max_new_tokens', 'do_sample', 'return_dict_in_generate',
               'top_k', 'top_p', 'temperature', 'output_hidden_states'}
    x = kwargs.get('inputs_embeds')
    return (not args and kwargs.keys() <= allowed and kwargs.get('do_sample') is False
            and kwargs.get('return_dict_in_generate') is True and kwargs.get('max_new_tokens') == steps
            and x is not None and x.shape == example.shape and x.dtype == example.dtype and x.device == example.device)


def _greedy(torch, predictor, inputs, steps):
    result = predictor(inputs_embeds=inputs, use_cache=True)
    tokens = [result.logits[:, -1].argmax(-1, keepdim=True)]
    for index in range(1, steps):
        result = predictor(input_ids=tokens[-1], generation_steps=index,
                           past_key_values=result.past_key_values, use_cache=True)
        tokens.append(result.logits[:, -1].argmax(-1, keepdim=True))
    return torch.cat(tokens, dim=-1)


def prepare(torch, talker):
    """Validate the graph against the installed generator before replacing any calls."""
    try:
        weight = talker.get_input_embeddings().weight
        if weight.device.type != 'cuda' or weight.dtype != torch.bfloat16 or talker.training:
            return None
        steps = talker.config.num_code_groups - 1
        if steps != 15:
            return None
        predictor = talker.code_predictor
        original = predictor.generate
        with torch.inference_mode():
            inputs = weight[:2].unsqueeze(0).clone()
            side = torch.cuda.Stream(device=weight.device)
            side.wait_stream(torch.cuda.current_stream())
            with torch.cuda.stream(side):
                for _ in range(3):
                    _greedy(torch, predictor, inputs, steps)
            torch.cuda.current_stream().wait_stream(side)
            graph = torch.cuda.CUDAGraph()
            with torch.cuda.graph(graph, stream=side):
                out = _greedy(torch, predictor, inputs, steps)
            for x in (weight[:2].unsqueeze(0), weight[2:4].unsqueeze(0)):
                ref = original(inputs_embeds=x, max_new_tokens=steps, do_sample=False,
                               output_hidden_states=True, return_dict_in_generate=True).sequences
                inputs.copy_(x)
                graph.replay()
                if not torch.equal(ref, out):
                    raise ValueError('Unsupported predictor generation rules')
    except (AttributeError, TypeError, ValueError, RuntimeError, NotImplementedError) as exc:
        logging.getLogger(__name__).warning('CUDA graph unavailable (%s). Using native Qwen generation.',
                                            type(exc).__name__)
        return None

    def generate(*args, **kwargs):
        if not compatible(inputs, steps, args, kwargs):
            return original(*args, **kwargs)
        inputs.copy_(kwargs['inputs_embeds'])
        graph.replay()
        # The next frame overwrites graph memory. The native talker consumes only sequences.
        return SimpleNamespace(sequences=out.clone())

    return generate


@contextmanager
def use_graph(talker, generate):
    if generate is None:
        yield
        return
    predictor = talker.code_predictor
    original = predictor.generate
    predictor.generate = generate
    try:
        yield
    finally:
        predictor.generate = original
