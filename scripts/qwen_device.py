"""Device policy shared by the optional TTS launcher and its smoke tests."""


def choose_device(requested, *, available, free_bytes):
    if requested == 'cuda' and not available:
        raise RuntimeError('CUDA unavailable. Install the matching accelerator, or use -Device cpu.')
    if requested != 'auto':
        return requested
    # Leave room for the decoder, Windows desktop and the 3D workbench.
    return 'cuda' if available and free_bytes >= 3584 * 1024**2 else 'cpu'


def resolve(torch, requested):
    if requested == 'cpu':
        return requested
    try:
        usable = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
        free = torch.cuda.mem_get_info()[0] if usable else 0
    except (RuntimeError, OSError):
        usable, free = False, 0
    return choose_device(requested, available=usable, free_bytes=free)
