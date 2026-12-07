<#
.SYNOPSIS
    TSF着せ替えゲーム ポータブル配布パッケージのビルドスクリプト

.DESCRIPTION
    Python Embeddable + ビルド済みReactフロントエンドを同梱した
    ポータブルパッケージを作成します。
    依存は uv.lock と package-lock.json に記録した版のとおりに入れます。
    フロントエンドの node_modules は npm ci で入れ直すため、開発サーバーは止めてから実行してください。

.PARAMETER Version
    パッケージバージョン (デフォルト: "dev")

.PARAMETER OutputDir
    出力ディレクトリ (デフォルト: "./dist")

.PARAMETER PythonVersion
    Python Embeddableバージョン (デフォルト: "3.12.13")

.PARAMETER NoZip
    ZIPパッケージ作成をスキップ

.PARAMETER SkipFrontend
    フロントエンドビルドをスキップ

.PARAMETER SkipPython
    Python環境構築をスキップ

.PARAMETER Provider
    画像生成プロバイダー。config.base.env と config.{Provider}.env をマージして config.env を生成。
    指定可能: novelai, nanogpt, selfhost, openrouter (デフォルト: novelai)

.PARAMETER Force
    既存出力を上書き

.EXAMPLE
    .\scripts\build_portable.ps1 -Version "1.0.0" -Provider novelai

.EXAMPLE
    .\scripts\build_portable.ps1 -Version "1.0.0" -Provider selfhost
#>

[CmdletBinding()]
param(
    [string]$Version = "dev",
    [string]$OutputDir = "./dist",
    [string]$PythonVersion = "3.12.10",
    [ValidateSet("novelai", "nanogpt", "selfhost", "openrouter")]
    [string]$Provider = "novelai",
    [switch]$NoZip,
    [switch]$SkipFrontend,
    [switch]$SkipPython,
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ============================================
# ヘルパー関数
# ============================================

function Write-Header {
    param([string]$Message)
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host "  $Message" -ForegroundColor Cyan
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host ""
}

function Write-Step {
    param([int]$Step, [int]$Total, [string]$Message)
    Write-Host "[$Step/$Total] $Message" -ForegroundColor Yellow
}

function Write-Success {
    param([string]$Message)
    Write-Host "      $([char]0x2713) $Message" -ForegroundColor Green
}

function Write-Failure {
    param([string]$Message, [int]$ExitCode = 1)
    Write-Host ""
    Write-Host "  エラー: $Message" -ForegroundColor Red
    Write-Host ""
    exit $ExitCode
}

function Get-DirectorySize {
    param([string]$Path)
    $size = (Get-ChildItem -Path $Path -Recurse -File | Measure-Object -Property Length -Sum).Sum
    return $size
}

function Format-FileSize {
    param([long]$Bytes)
    if ($Bytes -ge 1GB) { return "{0:N1} GB" -f ($Bytes / 1GB) }
    if ($Bytes -ge 1MB) { return "{0:N1} MB" -f ($Bytes / 1MB) }
    if ($Bytes -ge 1KB) { return "{0:N1} KB" -f ($Bytes / 1KB) }
    return "$Bytes B"
}

# ============================================
# パス定義
# ============================================

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$FrontendDir = Join-Path $RepoRoot "frontend"
$BackendDir = Join-Path $RepoRoot "backend"
$TemplatesDir = Join-Path $PSScriptRoot "templates"

$PackageName = "tsf_closet_v${Version}_${Provider}"
$OutputBase = Resolve-Path -Path $OutputDir -ErrorAction SilentlyContinue
if (-not $OutputBase) {
    $OutputBase = Join-Path $RepoRoot $OutputDir
}
$PackageDir = Join-Path $OutputBase $PackageName
$PythonDir = Join-Path $PackageDir "python_embeded"
$PackageBackendDir = Join-Path $PackageDir "backend"
$PackageStaticDir = Join-Path $PackageBackendDir "static"

$TempDir = Join-Path $OutputBase "temp"
$TotalSteps = 6

# ============================================
# 版番号と更新履歴の確認
# ============================================
# アプリは同梱の更新履歴の先頭の版を「いま使われている版」として扱う(案内役キャラが答える)。
# 配布物の版と食い違うと古い版を名乗るため、dev 以外では一致しなければビルドを止める
$ReleaseNotesFile = Join-Path $BackendDir "gateway\data\release_notes\release_notes.ja.md"
if ($Version -ne "dev") {
    $NotesVersion = ""
    if (Test-Path $ReleaseNotesFile) {
        $Heading = Select-String -Path $ReleaseNotesFile -Pattern '^## v(\d+\.\d+\.\d+\S*)' -Encoding UTF8 | Select-Object -First 1
        if ($Heading) { $NotesVersion = $Heading.Matches[0].Groups[1].Value }
    }
    if ($Version.TrimStart('v') -ne $NotesVersion) {
        Write-Failure "版番号が更新履歴と一致しません (-Version $Version / 更新履歴の先頭 v$NotesVersion)。backend\gateway\data\release_notes\release_notes.ja.md の先頭にこの版のリリースノートを追記してください。" 1
    }
}

# ============================================
# メイン処理
# ============================================

Write-Header "TSF着せ替えゲーム ポータブルパッケージビルド"
Write-Host "  バージョン: $Version" -ForegroundColor White
Write-Host "  プロバイダー: $Provider" -ForegroundColor White
Write-Host ""

# 出力先チェック
if (Test-Path $PackageDir) {
    if ($Force) {
        Write-Host "  既存の出力先を削除中: $PackageDir" -ForegroundColor Gray
        Remove-Item -Path $PackageDir -Recurse -Force
    } else {
        Write-Failure "出力先が既に存在します: $PackageDir`n       -Force で上書きしてください。" 5
    }
}

# 出力ディレクトリ作成
New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null

# ============================================
# Step 1: フロントエンドビルド
# ============================================

Write-Step 1 $TotalSteps "フロントエンドをビルド中..."

if ($SkipFrontend) {
    Write-Success "スキップ (-SkipFrontend)"
} else {
    # npm チェック
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        Write-Failure "npmが見つかりません。Node.jsをインストールしてください。" 1
    }

    Push-Location $FrontendDir
    try {
        # package-lock.json のとおりに入れ直す（npm install は lock を更新して版を変えることがある）。
        # npm ci は node_modules を消してから入れるので、開発サーバーは止めておくこと。
        # 依存のインストールスクリプトは実行しない（esbuild はプラットフォーム別のパッケージから動く）
        $npmOutput = & cmd /c "npm ci --ignore-scripts" 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Host $npmOutput -ForegroundColor Gray
            Write-Failure "npm ci に失敗しました。package.json を変えたときは package-lock.json も更新してください。" 2
        }

        # vite build (型チェックをスキップしてビルドのみ実行)
        $viteOutput = & cmd /c "npx vite build" 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Host $viteOutput -ForegroundColor Gray
            Write-Failure "フロントエンドのビルドに失敗しました。" 2
        }
        Write-Success "frontend/dist に出力完了"
    }
    finally {
        Pop-Location
    }
}

# ============================================
# Step 2: Python Embeddable ダウンロード
# ============================================

Write-Step 2 $TotalSteps "Python Embeddable をダウンロード中..."

if ($SkipPython) {
    Write-Success "スキップ (-SkipPython)"
} else {
    $PythonMajorMinor = ($PythonVersion -split '\.')[0..1] -join ''
    $PythonZipName = "python-$PythonVersion-embed-amd64.zip"
    $PythonUrl = "https://www.python.org/ftp/python/$PythonVersion/$PythonZipName"
    New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
    $PythonZipPath = Join-Path $TempDir $PythonZipName

    if (-not (Test-Path $PythonZipPath)) {
        try {
            Invoke-WebRequest -Uri $PythonUrl -OutFile $PythonZipPath -UseBasicParsing
        }
        catch {
            Write-Failure "Python Embeddableのダウンロードに失敗しました。URL: $PythonUrl" 3
        }
    }
    Write-Success "$PythonZipName をダウンロード"

    # 展開
    New-Item -ItemType Directory -Path $PythonDir -Force | Out-Null
    Expand-Archive -Path $PythonZipPath -DestinationPath $PythonDir -Force
    Write-Success "python_embeded/ に展開完了"
}

# ============================================
# Step 3: Python環境セットアップ
# ============================================

Write-Step 3 $TotalSteps "Python環境をセットアップ中..."

if ($SkipPython) {
    Write-Success "スキップ (-SkipPython)"
} else {
    $PythonMajorMinor = ($PythonVersion -split '\.')[0..1] -join ''

    # python312._pth を編集して import site を有効化
    $PthFile = Join-Path $PythonDir "python${PythonMajorMinor}._pth"
    if (Test-Path $PthFile) {
        $pthContent = Get-Content $PthFile -Raw
        # "#import site" のコメントを外す
        $pthContent = $pthContent -replace '#\s*import site', 'import site'
        # Lib\site-packages を追加 (なければ)
        if ($pthContent -notmatch 'Lib\\site-packages') {
            $pthContent = $pthContent.TrimEnd() + "`nLib\site-packages`n"
        }
        Set-Content -Path $PthFile -Value $pthContent -NoNewline
    }
    Write-Success "_pth ファイルを更新 (import site 有効化)"

    # get-pip.py をダウンロード・実行
    $GetPipUrl = "https://bootstrap.pypa.io/get-pip.py"
    $GetPipPath = Join-Path $TempDir "get-pip.py"
    if (-not (Test-Path $GetPipPath)) {
        try {
            Invoke-WebRequest -Uri $GetPipUrl -OutFile $GetPipPath -UseBasicParsing
        }
        catch {
            Write-Failure "get-pip.py のダウンロードに失敗しました。" 4
        }
    }

    $PythonExe = Join-Path $PythonDir "python.exe"
    $pipOutput = & $PythonExe $GetPipPath --no-warn-script-location 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host $pipOutput -ForegroundColor Gray
        Write-Failure "pip のインストールに失敗しました。" 4
    }
    Write-Success "pip をインストール"

    # requirements.txt を uv.lock から書き出す。
    # pyproject.toml から解決し直すと、開発で確かめた版より新しい版（リリース直後の版を含む）が入るため
    $RequirementsPath = Join-Path $BackendDir "requirements.txt"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Failure "uv が見つかりません。uv.lock から依存を書き出すために uv が必要です。" 4
    }
    $uvOutput = & uv export --project $BackendDir --locked --quiet --no-dev --no-emit-project --format requirements.txt -o $RequirementsPath 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host $uvOutput -ForegroundColor Gray
        Write-Failure "uv.lock から requirements.txt を書き出せませんでした。pyproject.toml を変えたときは backend で uv lock を実行してください。" 4
    }
    Write-Success "uv.lock から requirements.txt を書き出し"

    # 依存ライブラリインストール。ハッシュ付きなので、uv.lock に記録したファイル以外は入らない
    $installOutput = & $PythonExe -m pip install --require-hashes -r $RequirementsPath --no-warn-script-location 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host $installOutput -ForegroundColor Gray
        Write-Failure "依存ライブラリのインストールに失敗しました。" 4
    }

    $PackageCount = (& $PythonExe -m pip list --format=columns 2>$null | Select-Object -Skip 2 | Measure-Object).Count
    Write-Success "依存ライブラリをインストール ($PackageCount パッケージ)"
}

# ============================================
# Step 4: バックエンドコピー
# ============================================

Write-Step 4 $TotalSteps "バックエンドをコピー中..."

# gateway/ をコピー
$GatewaySrc = Join-Path $BackendDir "gateway"
$GatewayDst = Join-Path $PackageBackendDir "gateway"
Copy-Item -Path $GatewaySrc -Destination $GatewayDst -Recurse -Force
# __pycache__ を削除
Get-ChildItem -Path $GatewayDst -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Write-Success "gateway/ をコピー"

# サロンの効果音は再配布できない素材なのでリポジトリに無い(.gitignore)。
# 手元の gateway/data/bgm に置いたものが上のコピーで zip に入る。無くてもビルドは続ける
$SalonSeFiles = @("se01_salon_register.ogg", "se02_salon_ledger.ogg", "se03_salon_doorbell.ogg")
$MissingSalonSe = @($SalonSeFiles | Where-Object { -not (Test-Path (Join-Path $GatewayDst "data\bgm\$_")) })
if ($MissingSalonSe.Count -eq 0) {
    Write-Success "サロンの効果音を同梱"
} else {
    Write-Host "      ! サロンの効果音が見つかりません (この音は鳴りません): $($MissingSalonSe -join ', ')" -ForegroundColor Yellow
}

# workflows/ をコピー
$WorkflowsSrc = Join-Path $BackendDir "workflows"
if (Test-Path $WorkflowsSrc) {
    $WorkflowsDst = Join-Path $PackageBackendDir "workflows"
    Copy-Item -Path $WorkflowsSrc -Destination $WorkflowsDst -Recurse -Force
    Write-Success "workflows/ をコピー"
}

# images/ をコピー
$ImagesSrc = Join-Path $BackendDir "images"
if (Test-Path $ImagesSrc) {
    $ImagesDst = Join-Path $PackageBackendDir "images"
    Copy-Item -Path $ImagesSrc -Destination $ImagesDst -Recurse -Force
    Write-Success "images/ をコピー"
}

# migrations/ をコピー
$MigrationsSrc = Join-Path $BackendDir "migrations"
if (Test-Path $MigrationsSrc) {
    $MigrationsDst = Join-Path $PackageBackendDir "migrations"
    Copy-Item -Path $MigrationsSrc -Destination $MigrationsDst -Recurse -Force
    # __pycache__ を削除
    Get-ChildItem -Path $MigrationsDst -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
    Write-Success "migrations/ をコピー"
}

# alembic.ini をコピー
$AlembicIniSrc = Join-Path $BackendDir "alembic.ini"
if (Test-Path $AlembicIniSrc) {
    Copy-Item -Path $AlembicIniSrc -Destination $PackageBackendDir -Force
    Write-Success "alembic.ini をコピー"
}

# data/ ディレクトリ作成（空）
$DataDir = Join-Path $PackageBackendDir "data"
New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $DataDir "history_images") -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $DataDir "history_masks") -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $DataDir "preset_masks") -Force | Out-Null
Write-Success "data/ ディレクトリを作成"

# ============================================
# Step 5: フロントエンド配置
# ============================================

Write-Step 5 $TotalSteps "フロントエンドを配置中..."

$FrontendDistDir = Join-Path $FrontendDir "dist"
if (-not (Test-Path $FrontendDistDir)) {
    if ($SkipFrontend) {
        Write-Host "      ! フロントエンドビルド出力が見つかりません (スキップ中のため無視)" -ForegroundColor Yellow
    } else {
        Write-Failure "フロントエンドのビルド出力が見つかりません: $FrontendDistDir" 2
    }
} else {
    New-Item -ItemType Directory -Path $PackageStaticDir -Force | Out-Null
    Copy-Item -Path "$FrontendDistDir\*" -Destination $PackageStaticDir -Recurse -Force
    # Live2D Cubism Core は Live2D Proprietary Software License の配布物のため
    # パッケージに含めない。利用者が backend/static/live2d/vendor/ へ配置する
    $Live2dVendorDir = Join-Path $PackageStaticDir "live2d\vendor"
    if (Test-Path $Live2dVendorDir) {
        Remove-Item -Path $Live2dVendorDir -Recurse -Force
    }
    Write-Success "static/ に配置完了"
}

# ============================================
# Step 6: 設定ファイル生成
# ============================================

Write-Step 6 $TotalSteps "設定ファイルを生成中..."

# config.env: base + provider をマージして生成
$ConfigBasePath = Join-Path $TemplatesDir "config.base.env"
$ConfigProviderPath = Join-Path $TemplatesDir "config.$Provider.env"
$ConfigOutputPath = Join-Path $PackageDir "config.env"

$configContent = @()
if (Test-Path $ConfigBasePath) {
    $configContent += Get-Content $ConfigBasePath -Encoding UTF8
}
if (Test-Path $ConfigProviderPath) {
    $configContent += ""  # 空行で区切り
    $configContent += Get-Content $ConfigProviderPath -Encoding UTF8
} else {
    Write-Failure "プロバイダー設定ファイルが見つかりません: config.$Provider.env" 1
}
$configContent | Set-Content -Path $ConfigOutputPath -Encoding UTF8
Write-Success "config.env を生成 (base + $Provider)"

# start.bat
$StartBatTemplate = Join-Path $TemplatesDir "start.bat"
if (Test-Path $StartBatTemplate) {
    Copy-Item -Path $StartBatTemplate -Destination $PackageDir -Force
    Write-Success "start.bat を生成"
}

# stop.bat
$StopBatTemplate = Join-Path $TemplatesDir "stop.bat"
if (Test-Path $StopBatTemplate) {
    Copy-Item -Path $StopBatTemplate -Destination $PackageDir -Force
    Write-Success "stop.bat を生成"
}

# README files (README.{Provider}.txt のような版ごとのファイルがあれば、そちらを同じ名前で同梱する)
foreach ($readmeFile in @("README.txt", "README_update.txt", "README_en.txt", "README_en_update.txt")) {
    $readmePath = Join-Path $TemplatesDir $readmeFile
    $providerReadmeFile = $readmeFile -replace '\.txt$', ".$Provider.txt"
    $providerReadmePath = Join-Path $TemplatesDir $providerReadmeFile
    if (Test-Path $providerReadmePath) {
        Copy-Item -Path $providerReadmePath -Destination (Join-Path $PackageDir $readmeFile) -Force
        Write-Success "$readmeFile を生成 ($providerReadmeFile)"
    } elseif (Test-Path $readmePath) {
        Copy-Item -Path $readmePath -Destination $PackageDir -Force
        Write-Success "$readmeFile を生成"
    }
}

# LICENSE
$LicenseTemplate = Join-Path $TemplatesDir "LICENSE"
if (Test-Path $LicenseTemplate) {
    Copy-Item -Path $LicenseTemplate -Destination $PackageDir -Force
    Write-Success "LICENSE を生成"
}

# ============================================
# ZIP パッケージ作成
# ============================================

if (-not $NoZip) {
    Write-Host ""
    Write-Host "ZIPパッケージを作成中..." -ForegroundColor Yellow
    $ZipPath = Join-Path $OutputBase "$PackageName.zip"
    if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
    Compress-Archive -Path $PackageDir -DestinationPath $ZipPath -CompressionLevel Optimal
    Write-Success "ZIPパッケージを作成: $ZipPath"
}

# ============================================
# 完了
# ============================================

$PackageSize = Get-DirectorySize -Path $PackageDir
$FormattedSize = Format-FileSize -Bytes $PackageSize

Write-Header "ビルド完了！"
Write-Host "  出力先:     $PackageDir" -ForegroundColor White
Write-Host "  サイズ:     $FormattedSize" -ForegroundColor White
if (-not $NoZip) {
    $ZipSize = (Get-Item $ZipPath).Length
    Write-Host "  ZIPファイル: $ZipPath ($(Format-FileSize -Bytes $ZipSize))" -ForegroundColor White
}
Write-Host ""
