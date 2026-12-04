param(
    [string[]]$Modules = @('baozi', 'kuwo'),
    [string]$OutputDirectory = '',
    [string]$Keystore = '',
    [string]$CredentialFile = '',
    [string]$Alias = 'arcshelf-extensions'
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$pluginRoot = Join-Path $root 'plugins'
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'plugin-releases' }
$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
if (-not $env:JAVA_HOME -or -not $env:ANDROID_HOME) { throw 'Set JAVA_HOME and ANDROID_HOME before building plugins.' }
$signingRoot = Join-Path $env:USERPROFILE '.arcshelf\signing'
if (-not $Keystore) { $Keystore = Join-Path $signingRoot 'arcshelf-extensions-2026.jks' }
if (-not $CredentialFile) { $CredentialFile = Join-Path $signingRoot 'arcshelf-extensions-credentials.clixml' }
$keytool = Join-Path $env:JAVA_HOME 'bin/keytool.exe'
$toolsRoot = Join-Path $env:ANDROID_HOME 'build-tools/36.0.0'
$signer = Join-Path $toolsRoot 'apksigner.bat'
$aapt = Join-Path $toolsRoot 'aapt.exe'
$zipalign = Join-Path $toolsRoot 'zipalign.exe'
foreach ($path in @($keytool, $signer, $aapt, $zipalign)) { if (-not (Test-Path -LiteralPath $path)) { throw "Missing tool: $path" } }
if ((Test-Path -LiteralPath $Keystore) -ne (Test-Path -LiteralPath $CredentialFile)) { throw 'Signing files are incomplete; restore both files. Do not replace the signer.' }
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
if (-not (Test-Path -LiteralPath $Keystore)) {
    New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($Keystore)) -Force | Out-Null
    $randomBytes = New-Object byte[] 48
    [Security.Cryptography.RandomNumberGenerator]::Fill($randomBytes)
    $newSecret = [Convert]::ToBase64String($randomBytes)
    $protected = ConvertTo-SecureString -String $newSecret -AsPlainText -Force
    [PSCredential]::new($Alias, $protected) | Export-Clixml -LiteralPath $CredentialFile
    $env:ARCSHELF_PLUGIN_STORE_PASSWORD = $newSecret
    $newSecret = $null
    try {
        & $keytool -genkeypair -keystore $Keystore -alias $Alias -keyalg RSA -keysize 3072 -validity 12000 -dname 'CN=ArcShelf Source Extensions' -storetype JKS -storepass:env ARCSHELF_PLUGIN_STORE_PASSWORD -keypass:env ARCSHELF_PLUGIN_STORE_PASSWORD
        if ($LASTEXITCODE -ne 0) { throw 'Plugin signing-key generation failed.' }
    } finally { Remove-Item Env:ARCSHELF_PLUGIN_STORE_PASSWORD -ErrorAction SilentlyContinue }
}
$credential = Import-Clixml -LiteralPath $CredentialFile
try {
    $env:ARCSHELF_PLUGIN_STORE_PASSWORD = $credential.GetNetworkCredential().Password
    $tasks = @(foreach ($module in $Modules) {
        if ($module -notmatch '^[a-z][a-z0-9_-]+$' -or -not (Test-Path -LiteralPath (Join-Path $pluginRoot "$module/build.gradle.kts"))) { throw "Unknown plugin module: $module" }
        ":${module}:assembleRelease"
    })
    & (Join-Path $root 'gradlew.bat') -p $pluginRoot @tasks --console=plain
    if ($LASTEXITCODE -ne 0) { throw 'Plugin compilation failed.' }
    foreach ($module in $Modules) {
        $input = Join-Path $pluginRoot "$module/build/outputs/apk/release/$module-release-unsigned.apk"
        $badging = (& $aapt dump badging $input) -join "`n"
        if ($badging -notmatch "package: name='([^']+)' versionCode='([0-9]+)' versionName='([^']+)'") { throw 'Unable to read plugin package.' }
        $package = $Matches[1]; $code = [int]$Matches[2]; $version = $Matches[3]
        $output = Join-Path $OutputDirectory "ArcShelf-Plugin-$module-$version+$code.apk"
        if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath "$output.json")) { throw "Plugin release already exists: $output" }
        $aligned = Join-Path $OutputDirectory "$module-aligned.tmp.apk"
        & $zipalign -f 4 $input $aligned
        if ($LASTEXITCODE -ne 0) { throw 'Plugin ZIP alignment failed.' }
        & $signer sign --ks $Keystore --ks-key-alias $Alias --ks-pass env:ARCSHELF_PLUGIN_STORE_PASSWORD --key-pass env:ARCSHELF_PLUGIN_STORE_PASSWORD --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true --out $output $aligned
        if ($LASTEXITCODE -ne 0) { throw 'Plugin signing failed.' }
        $certificates = @()
        foreach ($range in @(@(24, 27), @(28, 32), @(33, 36))) {
            $proof = (& $signer verify --verbose --print-certs --min-sdk-version $range[0] --max-sdk-version $range[1] $output) -join "`n"
            if ($LASTEXITCODE -ne 0 -or $proof -notmatch 'certificate SHA-256 digest: ([0-9a-f]{64})') { throw 'Plugin signature verification failed.' }
            $certificates += $Matches[1]
        }
        if (@($certificates | Select-Object -Unique).Count -ne 1) { throw 'Plugin certificate differs across Android API groups.' }
        $record = [ordered]@{ package_name = $package; version_code = $code; version_name = $version; signer_sha256 = $certificates[0]; apk_sha256 = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant(); apk_size = (Get-Item -LiteralPath $output).Length; api_ranges = @('24-27', '28-32', '33-36') }
        $record | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$output.json" -Encoding utf8
        $absoluteAligned = [IO.Path]::GetFullPath($aligned)
        if ([IO.Path]::GetDirectoryName($absoluteAligned) -ne $OutputDirectory -or [IO.Path]::GetFileName($absoluteAligned) -ne "$module-aligned.tmp.apk") { throw 'Unsafe intermediate path.' }
        Remove-Item -LiteralPath $absoluteAligned
        Write-Output "$output ($($record.apk_size) bytes; SHA-256 $($record.apk_sha256))"
    }
} finally { Remove-Item Env:ARCSHELF_PLUGIN_STORE_PASSWORD -ErrorAction SilentlyContinue; $credential = $null }
