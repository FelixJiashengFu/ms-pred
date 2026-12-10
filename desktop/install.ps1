#Requires -Version 5.1
[CmdletBinding()]
param([string]$WeightsDirectory)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repo = Split-Path -Parent $PSScriptRoot
$toolsDir = Join-Path $repo '.iceberg-tools'
$modelDir = Join-Path $repo 'models\iceberg-2.0'
$venv = Join-Path $repo '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
$uvUrl = 'https://github.com/astral-sh/uv/releases/download/0.12.5/uv-x86_64-pc-windows-msvc.zip'
$uvDigest = '4c4d49d8738847d9b71ba319e49a5688c93eac0fe6204b1df24e98528dddf39a'
$weightsUrl = 'https://www.dropbox.com/scl/fo/d73o0o4u5ymr9ubtp3m7j/AL4r7e3p9ElV0ewBwDCScbM?rlkey=tr99zkzy208ol8aw0pfsdsf5v&dl=1'
$digests = [ordered]@{
    'iceberg_dag_gen_msg_best.ckpt' = '57a79845fba4293ab2332c1960baa1f0978f8958ccd733a6a96d4f76097640bf'
    'iceberg_dag_inten_msg_best.ckpt' = 'ab07f9097fb09c09e87bdc2c08e5500995fd12c1fb2ea2ee4f85b39673b40c0c'
}

function Assert-Digest([string]$Path, [string]$Expected) {
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try { $actual = [BitConverter]::ToString($sha256.ComputeHash($stream)).Replace('-', '') }
        finally { $stream.Dispose() }
    } finally { $sha256.Dispose() }
    if ($actual -ne $Expected) {
        throw "SHA256 mismatch: $Path. Check the file and retry."
    }
}

function Save-Download([string]$Uri, [string]$Destination) {
    $curl = Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($curl) {
        & $curl.Source --fail --location --silent --show-error --retry 3 --output $Destination $Uri
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $Uri" }
    } else {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $Destination
    }
}

function Copy-ArchiveMember($Archive, [string]$Name, [string]$Destination) {
    $members = @($Archive.Entries | Where-Object { $_.Name -ceq $Name })
    if ($members.Count -ne 1) { throw "Expected one '$Name' entry in the archive." }
    [IO.Compression.ZipFileExtensions]::ExtractToFile($members[0], $Destination)
}

if (-not [Environment]::Is64BitOperatingSystem -or
        [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This installation requires x64 Windows.'
}
if (-not (Test-Path -LiteralPath (Join-Path $repo 'src\ms_pred\dag_pred\joint_model.py'))) {
    throw 'Extract the full ICEBERG workbench release before running Install.cmd.'
}
if ($WeightsDirectory) {
    $WeightsDirectory = (Resolve-Path -LiteralPath $WeightsDirectory).Path
}
[IO.Directory]::CreateDirectory($toolsDir) | Out-Null
# Serialize installers in one checkout, including two simultaneous double-clicks.
$lockPath = Join-Path $toolsDir 'install.lock'
try {
    $installLock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
} catch [IO.IOException] {
    throw "Cannot acquire $lockPath. Check for another running installer."
}

$staging = Join-Path $toolsDir ('install-' + [Guid]::NewGuid().ToString('N'))
try {
    [IO.Directory]::CreateDirectory($staging) | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $uvCommand = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue
    $uv = if ($uvCommand) { $uvCommand.Source } else { Join-Path $toolsDir 'uv.exe' }
    if (-not (Test-Path -LiteralPath $uv -PathType Leaf)) {
        Write-Host 'Downloading uv from the official Astral release...'
        $zipPath = Join-Path $staging 'uv.zip'
        Save-Download $uvUrl $zipPath
        Assert-Digest $zipPath $uvDigest
        $zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
        try { Copy-ArchiveMember $zip 'uv.exe' (Join-Path $staging 'uv.exe') }
        finally { $zip.Dispose() }
        [IO.File]::Move((Join-Path $staging 'uv.exe'), $uv)
    }

    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        & $uv venv --python 3.11 $venv
        if ($LASTEXITCODE -ne 0) { throw 'uv could not create the Python 3.11 environment.' }
    }
    & $python -c "import sys,sysconfig; sys.exit(0 if sys.version_info[:2] == (3,11) and sysconfig.get_platform() == 'win-amd64' else 1)"
    if ($LASTEXITCODE -ne 0) { throw "The environment at $venv must use x64 CPython 3.11." }
    & $uv pip install --python $python -r (Join-Path $PSScriptRoot 'requirements-windows-cpu.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Could not install desktop dependencies.' }
    & $uv pip check --python $python
    if ($LASTEXITCODE -ne 0) { throw 'The installed Python dependencies are incompatible.' }

    [IO.Directory]::CreateDirectory($modelDir) | Out-Null
    $missing = @()
    foreach ($name in $digests.Keys) {
        $destination = Join-Path $modelDir $name
        if (Test-Path -LiteralPath $destination) {
            Assert-Digest $destination $digests[$name]
        } else {
            $missing += $name
        }
    }
    if ($missing.Count -gt 0) {
        if ($WeightsDirectory) {
            foreach ($name in $missing) {
                [IO.File]::Copy((Join-Path $WeightsDirectory $name), (Join-Path $staging $name))
            }
        } else {
            Write-Host 'Downloading the authors'' public MassSpecGym archive (~763 MB)...'
            $zipPath = Join-Path $staging 'weights.zip'
            Save-Download $weightsUrl $zipPath
            $zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
            try {
                foreach ($name in $missing) { Copy-ArchiveMember $zip $name (Join-Path $staging $name) }
            } finally { $zip.Dispose() }
        }
        foreach ($name in $missing) { Assert-Digest (Join-Path $staging $name) $digests[$name] }
        foreach ($name in $missing) {
            [IO.File]::Move((Join-Path $staging $name), (Join-Path $modelDir $name))
        }
    }
    Write-Host 'ICEBERG workbench dependencies and both model weights are ready.'
} finally {
    # Remove only files created in this installation's unique staging directory.
    foreach ($name in (@('uv.zip', 'uv.exe', 'weights.zip') + @($digests.Keys))) {
        [IO.File]::Delete((Join-Path $staging $name))
    }
    if ([IO.Directory]::Exists($staging)) { [IO.Directory]::Delete($staging) }
    $installLock.Dispose()
}
