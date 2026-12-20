param(
    [Parameter(Mandatory)][ValidateSet('Prepare','Start','Check','Stop')][string]$Action,
    [string]$Python = 'python',
    [ValidateSet('auto','cpu','cuda')][string]$Device = 'auto',
    [ValidateSet('all','asr','tts','decision')][string]$Kind = 'all',
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_-]{0,30}$')][string]$Speaker = 'Vivian'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repo
$cache = 'tmp/qwen-models'
$gguf = "$cache/decision/qwen-q4.gguf"
$llama = 'tmp/llama-runtime/llama-server.exe'
function Run-Checked([string]$Command, [string[]]$Arguments) {
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Command failed with exit code $LASTEXITCODE" }
}
function Assert-Hash($Path, $Expected) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash -ne $Expected) { throw "Checksum mismatch for $Path" }
}
if ($Action -eq 'Prepare') {
    $models = @{
        asr = @('Qwen/Qwen3-ASR-0.6B','5eb144179a02acc5e5ba31e748d22b0cf3e303b0',
            'qwen-asr==0.0.6','transformers==4.57.6')
        tts = @('Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice','85e237c12c027371202489a0ec509ded67b5e4b5',
            'qwen-tts==0.1.1','transformers==4.57.3','torchaudio==2.16.0')
    }
    foreach ($modelKind in @('asr','tts')) {
        if ($Kind -ne 'all' -and $Kind -ne $modelKind) { continue }
        $runtime = "tmp/qwen-$modelKind-runtime"
        $envPython = "$runtime/Scripts/python.exe"
        $model = $models[$modelKind]
        if (!(Test-Path -LiteralPath $envPython)) { Run-Checked $Python @('-m','venv',$runtime) }
        Run-Checked $envPython (@('-m','pip','install','fastapi==0.162.0','uvicorn==0.34.0','torch==2.16.0') + $model[2..($model.Count-1)])
        if (!(Test-Path -LiteralPath "$cache/$modelKind/model.safetensors")) {
            Run-Checked 'hf' @('download',$model[0],'--revision',$model[1],'--local-dir',"$cache/$modelKind")
        }
    }
    if ($Kind -in @('all','asr')) {
        Assert-Hash "$cache/asr/model.safetensors" '79d6cbd4c98c7bbffe9db2edac07f56cd6637d0d5944b27f6c2b8353840323ea'
    }
    if ($Kind -in @('all','tts')) {
        Assert-Hash "$cache/tts/model.safetensors" 'bc3c7e785eb961179c25450d1acff03f839e0002f2f3a5aeb67b5735c0fa2adb'
        Assert-Hash "$cache/tts/speech_tokenizer/model.safetensors" '836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258'
        if ($Device -eq 'cuda') {
            Run-Checked 'tmp/qwen-tts-runtime/Scripts/python.exe' @('-m','pip','install','--no-deps',
                '--require-hashes','--only-binary=:all:','--index-url','https://download.pytorch.org/whl/cu126',
                '--target','tmp/qwen-cuda126','--upgrade','-r','scripts/requirements-qwen-cu126.txt')
        }
    }
    if ($Kind -notin @('all','decision')) { exit }
    if (!(Test-Path -LiteralPath $gguf)) {
        $source = 'Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
        Run-Checked 'hf' @('download','bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF',$source,
            '--revision','ae44f08e1392f39c0e474af10c3ff8355c8b6688','--local-dir',"$cache/decision")
        Move-Item -LiteralPath "$cache/decision/$source" -Destination $gguf
    }
    Assert-Hash $gguf '2fde00ce69dd4899c70d020845e2638353015bba0fdf161b3eb965f2bca4464e'
    if (!(Test-Path -LiteralPath $llama)) {
        $zip = 'tmp/llama-b13435-bin-win-cpu-x64.zip'
        Run-Checked 'curl.exe' @('-fsSL','--retry','3','-o',$zip,'https://github.com/ggml-org/llama.cpp/releases/download/b13435/llama-b13435-bin-win-cpu-x64.zip')
        Assert-Hash $zip '370cb8d2d0c1735a5fb83eec6d4a6916f39566b9fbb864baee9f0d409b47189c'
        Expand-Archive -LiteralPath $zip -DestinationPath 'tmp/llama-runtime' -Force
    }
    exit
}
$services = @(
    @{Name='asr'; Port=18091; Exe='tmp/qwen-asr-runtime/Scripts/python.exe'; Match='scripts/qwen_speech.py asr';
      Args="scripts/qwen_speech.py asr --model-dir $cache/asr --port 18091"},
    @{Name='tts'; Port=18092; Exe='tmp/qwen-tts-runtime/Scripts/python.exe'; Match='scripts/qwen_speech.py tts';
      Args="scripts/qwen_speech.py tts --model-dir $cache/tts --port 18092 --speaker $Speaker --device $Device"},
    @{Name='decision'; Port=18093; Exe=$llama; Match='llama-server.exe';
      Args="-m $gguf --alias Qwen/Qwen3-4B-Instruct-2507 --host 127.0.0.1 --port 18093 --ctx-size 4096 --threads 5 --parallel 1 --no-ui"}
)
foreach ($service in $services) {
    if ($Kind -ne 'all' -and $service.Name -ne $Kind) { continue }
    $port = $service.Port
    $listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if ($Action -eq 'Check') {
        Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 5 | ConvertTo-Json -Compress
        continue
    }
    $logs = New-Item -ItemType Directory -Path 'tmp/qwen-logs' -Force
    $receipt = Join-Path $logs.FullName "$($service.Name).pid"
    if ($Action -eq 'Stop') {
        if (!(Test-Path -LiteralPath $receipt)) { continue }
        $recordedId = [int](Get-Content -LiteralPath $receipt -TotalCount 1)
        $recordedProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$recordedId"
        if ($recordedProcess.CommandLine -like "*$($service.Match)*--port $port*") {
            foreach ($item in $listener) {
                if ($item.OwningProcess -eq $recordedId) { continue }
                $child = Get-CimInstance Win32_Process -Filter "ProcessId=$($item.OwningProcess)"
                if ($child.ParentProcessId -eq $recordedId -and $child.CommandLine -like "*$($service.Match)*--port $port*") {
                    Stop-Process -Id $item.OwningProcess -ErrorAction SilentlyContinue
                }
            }
            Stop-Process -Id $recordedId -ErrorAction SilentlyContinue
        }
        continue
    }
    if ($listener) { continue }
    $modelPath = $env:PYTHONPATH
    if ($service.Name -eq 'tts' -and $Device -ne 'cpu' -and
        (Test-Path -LiteralPath 'tmp/qwen-cuda126/torch/__init__.py') -and
        (Test-Path -LiteralPath 'tmp/qwen-cuda126/torchaudio/__init__.py')) {
        $modelPath = (Resolve-Path -LiteralPath 'tmp/qwen-cuda126').Path
    }
    if ($service.Name -eq 'asr' -and $repo -match '[^\x00-\x7F]') {
        $deps = Join-Path $env:TEMP 'zhiyan-asr-dependencies'
        if ($deps -match '[^\x00-\x7F]') { throw 'ASR requires an ASCII-only temporary directory.' }
        New-Item -ItemType Directory -Path $deps -Force | Out-Null
        Copy-Item -LiteralPath 'tmp/qwen-asr-runtime/Lib/site-packages/nagisa' -Destination $deps -Recurse -Force
        $modelPath = $deps
    }
    $launch = @{
        FilePath=(Resolve-Path -LiteralPath $service.Exe).Path; ArgumentList=$service.Args
        WorkingDirectory=$repo; WindowStyle='Hidden'; PassThru=$true
        RedirectStandardOutput="$($logs.FullName)/$($service.Name).out"
        RedirectStandardError="$($logs.FullName)/$($service.Name).err"
    }
    $savedPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = $modelPath
        $process = Start-Process @launch
    } finally {
        $env:PYTHONPATH = $savedPath
    }
    Set-Content -LiteralPath $receipt -Value $process.Id -Encoding ascii
}
