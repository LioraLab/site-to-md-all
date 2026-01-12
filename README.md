# Site to Markdown Converter

웹사이트의 페이지들을 크롤링하여 구조화된 Markdown 파일로 일괄 변환해주는 자동화 도구입니다.
URL 수집은 **Firecrawl** (Self-hosted)을 사용하고, 변환은 **html2markdown** CLI를 활용하여 고품질의 마크다운 문서를 생성합니다.

## ✨ 기능

- **Hybrid Crawling**: Firecrawl을 통해 사이트의 하위 링크 구조를 빠짐없이 수집합니다.
- **Local Conversion**: 로컬 CLI 도구를 사용하여 빠르고 안정적으로 HTML을 Markdown으로 변환합니다.
- **Structure Mirroring**: 웹사이트의 URL 경로(`path`) 구조를 그대로 로컬 폴더 구조로 재현합니다.
- **Parallel Processing**: 멀티스레딩을 지원하여 대량의 페이지도 빠르게 변환합니다.
- **Auto-Recovery**: 실패한 페이지에 대한 재시도 로직과 타임아웃 관리가 포함되어 있습니다.

## 🚀 시작하기

### 1. 사전 요구사항 (Prerequisites)

이 도구를 사용하기 위해서는 다음 환경이 구성되어 있어야 합니다.

1.  **Firecrawl (Self-hosted)**
    *   로컬 Docker 환경에서 Firecrawl 서비스가 실행 가능해야 합니다. (기본 포트: `13200`)
    *   이 프로젝트는 설정된 경로(`FIRECRAWL_DIR`)에 있는 Firecrawl Docker Compose를 자동으로 제어합니다.
2.  **html2markdown CLI**
    *   실제 변환을 담당하는 도구입니다. 시스템 PATH에 설치되어 있어야 합니다.
    *   설치 예시 (Go): `go install github.com/JohannesKaufmann/html-to-markdown/v2/cmd/html2markdown@latest`
3.  **Python 3.10+**

### 2. 설치 및 설정

1.  **레포지토리 클론 및 이동**
    ```bash
    cd site-to-md-all
    ```

2.  **경로 및 포트 설정 (선택 사항)**
    *   `run_site_to_md.sh` 파일을 열어 다음 변수들을 환경에 맞게 수정하세요.
    ```bash
    FIRECRAWL_DIR="$HOME/workspace/toolbox/firecrawl" # Firecrawl 설치 경로
    FIRECRAWL_PORT=13200                            # Firecrawl 서비스 포트
    ```

### 3. 사용법

터미널에서 실행 스크립트를 실행합니다. 의존성 설치부터 서비스 실행까지 자동으로 처리됩니다.

```bash
./run_site_to_md.sh
```

1.  **서비스 확인**: Firecrawl 컨테이너가 실행 중인지 확인하고, 없으면 자동으로 시작합니다.
2.  **Target URL 입력**: 변환하고 싶은 웹사이트의 URL을 입력합니다. (예: `https://docs.example.com/guide`)
    *   `l 500`: 수집 페이지 제한을 500개로 변경 (기본값 100)
    *   `n`: 프로그램 종료
3.  **결과 확인**: 작업이 완료되면 `crawl-data/YYYYMMDD_.../` 폴더에 마크다운 파일들이 생성됩니다.

## ⚙️ 상세 설정

`hybrid_crawl.py` 파일 상단의 상수를 수정하여 동작 방식을 조정할 수 있습니다.

| 상수 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `DEFAULT_LIMIT` | `100` | 기본 URL 수집 최대 개수 |
| `MAX_WORKERS` | `4` | 병렬 변환 작업 스레드 개수 |
| `CRAWL_TIMEOUT` | `600` | Firecrawl URL 수집 타임아웃 (초) |
| `CONVERSION_TIMEOUT` | `60` | 개별 페이지 변환 타임아웃 (초) |
| `MAX_GLOBAL_RETRIES` | `5` | 변환 실패 시 전체 재시도 횟수 |

## 📂 프로젝트 구조

```text
.
├── run_site_to_md.sh      # [Entry Point] 실행 스크립트 (환경 설정, Docker 제어)
├── hybrid_crawl.py        # [Main Logic] URL 수집 및 작업 분배 관리
├── requirements.txt       # Python 의존성 목록
├── scripts/
│   └── convert_to_md.sh   # [Converter] 단일 페이지 변환 쉘 스크립트
├── retry_urls.txt         # [Retry Log] 최종적으로 변환에 실패한 URL 목록
└── crawl-data/            # [Output] 변환된 마크다운 파일 저장소
```

## 🔄 재시도 및 실패 관리 (`retry_urls.txt`)

변환 작업 중 에러(타임아웃, 네트워크 불안정 등)가 발생하면 프로그램은 자동으로 설정된 횟수만큼 재시도를 수행합니다.

- **자동 재시도**: `MAX_GLOBAL_RETRIES` 설정만큼 실패한 URL들만 따로 모아 다시 시도합니다.
- **실패 기록**: 모든 재시도 후에도 최종적으로 실패한 URL들은 프로젝트 루트의 `retry_urls.txt`에 저장됩니다.
- **활용**: 이 목록을 보고 특정 페이지의 문제를 파악하거나, 나중에 해당 파일의 URL들만 다시 크롤링하는 용도로 사용할 수 있습니다.

## 🛠 문제 해결

*   **`html2markdown: command not found`**: CLI 도구가 설치되지 않았거나 PATH에 잡히지 않은 경우입니다. 설치 후 `html2markdown --version`으로 확인해 보세요.
*   **Firecrawl 연결 실패**: Docker가 실행 중인지, `FIRECRAWL_PORT`에 설정된 포트가 열려 있는지 확인하세요.
