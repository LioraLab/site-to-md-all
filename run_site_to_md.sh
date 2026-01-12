#!/bin/bash

# === 설정 ===
# 사용자 환경에 맞춰 Firecrawl 설치 경로를 수정하세요.
FIRECRAWL_DIR="$HOME/workspace/toolbox/firecrawl"
FIRECRAWL_PORT=13200
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
UI_BOTTOM_MARGIN=5  # 하단 여백 줄 수

# 컬러 설정
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "\n${CYAN}========================================${NC}"
echo -e "${CYAN}   Site to MD Automation${NC}"
echo -e "${CYAN}========================================${NC}"

# 1. Firecrawl 실행 확인
echo -e "\n${YELLOW}[1/2] Firecrawl 서비스 확인...${NC}"
if curl -s "http://localhost:$FIRECRAWL_PORT" > /dev/null; then
    echo -e "${GREEN}  - 실행 중${NC}"
else
    echo -e "  - Docker 컨테이너 시작 중..."
    cd "$FIRECRAWL_DIR" && docker-compose up -d > /dev/null 2>&1
fi

# 2. 서비스 준비 대기 (Health Check Loop)
echo -e "\n${YELLOW}[2/2] 서비스 연결 대기...${NC}"

wait_for_service() {
    local port=$1
    local name=$2
    local retries=30
    local count=0

    echo -n "  - $name (Port $port): "
    while ! curl -s "http://localhost:$port" > /dev/null; do
        sleep 1
        ((count++))
        if [ $count -ge $retries ]; then
            echo -e "${RED}FAILED${NC}"
            return 1
        fi
    done
    echo -e "${GREEN}OK${NC}"
    return 0
}

wait_for_service "$FIRECRAWL_PORT" "Firecrawl"
check1=$?

if [ $check1 -ne 0 ]; then
    echo -e "\n${RED}Error: 서비스 시작 실패. Docker 로그를 확인하세요.${NC}"
    exit 1
fi

# 3. 파이썬 스크립트 실행
echo -e "\n${GREEN}모든 시스템 준비 완료.${NC}"

# 프로젝트 디렉토리로 이동
cd "$SCRIPT_DIR"

# 가상환경 활성화 및 의존성 체크
if [ -d ".venv" ]; then
    source .venv/bin/activate
    
    # requests 모듈이 없을 때만 설치 진행
    if ! python3 -c "import requests" 2>/dev/null; then
        echo -e "${YELLOW}Installing dependencies...${NC}"
        if [ -f "requirements.txt" ]; then
            pip install -r requirements.txt
        fi
    fi
fi

while true; do
    python3 hybrid_crawl.py
    exit_status=$?

    # 파이썬에서 'n'을 입력하여 sys.exit(10)으로 종료된 경우
    if [ $exit_status -eq 10 ]; then
        echo -e "\n${YELLOW}종료를 선택했습니다. 컨테이너를 중단합니다...${NC}"
        
        if [ -d "$FIRECRAWL_DIR" ]; then
            echo -n "  - Stopping Firecrawl... "
            cd "$FIRECRAWL_DIR" && docker-compose down > /dev/null 2>&1
            echo -e "${GREEN}Done${NC}"
        fi
        
        echo -e "\n${GREEN}종료되었습니다.${NC}"
        break
    fi

    # 한 사이트 작업이 끝나면 다시 루프 상단으로 가서 파이썬 스크립트 실행 (새 URL 입력 대기)
    cd "$SCRIPT_DIR"
done