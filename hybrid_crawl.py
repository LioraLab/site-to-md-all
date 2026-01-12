import requests
import time
import os
import sys
import re
import concurrent.futures
import subprocess
from urllib.parse import urlparse
from datetime import datetime

# === 설정 ===
FIRECRAWL_API = "http://localhost:13200"   # URL 수집용
CONVERTER_SCRIPT = "scripts/convert_to_md.sh" # 변환용 스크립트
BASE_OUTPUT_DIR = "crawl-data"            # 최상위 저장 폴더
DEFAULT_LIMIT = 100                       # 기본 수집 페이지 수
MAX_GLOBAL_RETRIES = 5                    # 변환 실패 시 최대 재시도 횟수
CONVERSION_TIMEOUT = 60                   # 개별 페이지 변환 타임아웃 (초)
CRAWL_TIMEOUT = 1200                       # URL 수집(Firecrawl) 타임아웃 (초)
UI_BOTTOM_MARGIN = 1                      # 작업 중 터미널 하단 여백 줄 수
MAX_WORKERS = 4                           # 병렬 처리 개수

# === UI용 컬러 클래스 ===
class C:
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    GRAY = '\033[90m'
    BOLD = '\033[1m'
    END = '\033[0m'

# 윈도우 터미널 컬러 지원 활성화 (Windows만 해당)
if os.name == 'nt':
    os.system('color')

def print_header():
    print(f"\n{C.CYAN}" + "="*60)
    print(f"  {C.BOLD}Hybrid Crawler{C.END}{C.CYAN}")
    print("="*60 + f"{C.END}\n")

def print_progress_bar(iteration, total, prefix='', suffix='', length=30):
    """터미널에 진행률 바를 그립니다."""
    percent = ("{0:.1f}").format(100 * (iteration / float(total)))
    filled_length = int(length * iteration // total)
    bar = '█' * filled_length + '-' * (length - filled_length)
    
    # 중단 안내를 진행률 바 옆에 포함
    stop_hint = f" {C.GRAY}(Ctrl+C to stop){C.END}"
    
    # 하단 여백 확보 (UI_BOTTOM_MARGIN 사용)
    margin = "\n" * UI_BOTTOM_MARGIN + f"\033[{UI_BOTTOM_MARGIN}A" 
    
    # \r로 커서를 앞으로 당겨서 덮어쓰기, \033[K로 잔여 문자 제거
    sys.stdout.write(f'\r{prefix} |{C.GREEN}{bar}{C.END}| {percent}% {suffix}{stop_hint}\033[K{margin}')
    sys.stdout.flush()
    if iteration == total:
        print() # 완료 시 줄바꿈만 하고 여백 코드는 제거됨 (자연스럽게 스크롤)

def get_target_url():
    global DEFAULT_LIMIT
    print_header()
    while True:
        print(f"{C.BOLD}Target URL을 입력하세요. (여러 개는 콤마나 공백으로 구분){C.END}")
        print(f"  {C.CYAN}→{C.END} 종료: {C.YELLOW}n{C.END}")
        print(f"  {C.CYAN}→{C.END} 한도 변경: {C.YELLOW}l 숫자{C.END} (현재: {C.CYAN}{DEFAULT_LIMIT}{C.END})")
        print() # 간격 확보
        
        # 입력 대기 시 하단 여백 확보
        print("\n" * UI_BOTTOM_MARGIN + f"\033[{UI_BOTTOM_MARGIN+1}A", end="")
        user_input = input(f"  {C.GREEN}❯{C.END} ").strip()
        
        if user_input.lower() == 'n':
            return ['EXIT']
        
        # 'l' 또는 'limit' 명령어 지원
        if user_input.lower().startswith('l ') or user_input.lower().startswith('limit '):
            try:
                parts = user_input.split()
                if len(parts) == 2 and parts[1].isdigit() and int(parts[1]) > 0:
                    new_limit = int(parts[1])
                    DEFAULT_LIMIT = new_limit
                    print(f"  {C.GREEN}✔ Limit updated: {new_limit}{C.END}\n")
                    continue
                else:
                    print(f"  {C.RED}✘ Error: 올바른 숫자를 입력하세요. (예: l 100){C.END}\n")
                    continue
            except:
                print(f"  {C.RED}✘ Error: 잘못된 입력입니다.{C.END}\n")
                continue

        if user_input:
            # 콤마를 공백으로 치환 후 공백 기준으로 분리
            urls = [u.strip() for u in user_input.replace(',', ' ').split() if u.strip()]
            if urls:
                return urls
            
        print(f"  {C.RED}✘ Error: 주소를 입력해야 합니다.{C.END}")

def make_session_dir(target_url):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    parsed = urlparse(target_url)
    domain_path = parsed.netloc + parsed.path
    safe_url_str = re.sub(r'[^a-zA-Z0-9]', '_', domain_path).strip('_')
    
    folder_name = f"{timestamp}-{safe_url_str}"
    full_path = os.path.join(BASE_OUTPUT_DIR, folder_name)
    
    if not os.path.exists(full_path):
        os.makedirs(full_path)
    
    return full_path

def get_urls_from_firecrawl(target_url, limit=DEFAULT_LIMIT):
    print(f"\n{C.BOLD}Step 1: URL 수집 중...{C.END}")
    print(f"  Target: {C.CYAN}{target_url}{C.END}")
    print(f"  Limit : {C.CYAN}{limit} pages{C.END}\n") # 하단 여백 추가
    
    payload = {
        "url": target_url,
        "limit": limit, 
        "scrapeOptions": { "formats": ["links"] }
    }
    
    try:
        max_crawl_retries = 3
        for attempt in range(max_crawl_retries):
            if attempt > 0:
                print(f"  {C.YELLOW}⟳ Retrying crawl ({attempt}/{max_crawl_retries-1})...{C.END}")
                time.sleep(3)

            try:
                res = requests.post(f"{FIRECRAWL_API}/v2/crawl", json=payload, timeout=10)
                res.raise_for_status()
                job_id = res.json().get('id')
                
                start_time = time.time()
                
                while True:
                    # 상태 확인 루프
                    elapsed = int(time.time() - start_time)
                    
                    # 하단 여백 확보 (UI_BOTTOM_MARGIN 사용)
                    margin = "\n" * UI_BOTTOM_MARGIN + f"\033[{UI_BOTTOM_MARGIN}A"

                    # \033[K는 커서 위치부터 줄 끝까지 지우는 코드
                    msg = f"  Processing... ({elapsed}s) {C.GRAY}- Ctrl+C to stop{C.END}"
                    sys.stdout.write(f"\r{msg}\033[K{margin}") 
                    sys.stdout.flush()

                    # 타임아웃 처리
                    if elapsed > CRAWL_TIMEOUT: 
                        print(f"\n  {C.RED}Error: Crawl timeout.{C.END}")
                        break

                    try:
                        status_res = requests.get(f"{FIRECRAWL_API}/v1/crawl/{job_id}", timeout=5)
                        status_data = status_res.json()
                    except:
                        time.sleep(2)
                        continue

                    status = status_data.get('status')
                    
                    if status == 'completed':
                        print(f"\n  {C.GREEN}Completed!{C.END}")
                        data_list = status_data.get('data', [])
                        urls = []
                        for item in data_list:
                            if isinstance(item, dict):
                                if 'sourceURL' in item: urls.append(item['sourceURL'])
                                elif 'metadata' in item: urls.append(item['metadata'].get('sourceURL'))
                        
                        urls = list(set(urls)) 
                        if not urls and target_url not in urls: urls.append(target_url)

                        print(f"  Found {C.BOLD}{len(urls)}{C.END} pages.")
                        return urls
                    
                    elif status == 'failed':
                        print(f"\n  {C.RED}Error: Firecrawl 실패!{C.END} {status_data.get('error', '')}")
                        break # 내부 루프 탈출 -> 외부 루프(재시도)로 이동
                    
                    time.sleep(2)
                    
            except Exception as e:
                print(f"\n  {C.RED}Error: Connection failed.{C.END} {e}")
                # 예외 발생 시 다음 시도로 넘어감

    except KeyboardInterrupt:
        print(f"\n\n  {C.YELLOW}⚠️  URL 수집이 사용자에 의해 중단되었습니다.{C.END}")
        return [target_url] # 중단 시 입력한 메인 URL 1개만이라도 시도하게 함

    print(f"\n  {C.RED}Warning: 링크 수집에 최종 실패했습니다. 입력한 URL 1개만 시도합니다.{C.END}")
    return [target_url]

def convert_url_to_md(url, save_dir, base_prefix):
    parsed = urlparse(url)
    path = parsed.path
    
    if path.startswith(base_prefix):
        relative_path = path[len(base_prefix):]
    else:
        relative_path = path

    # 디렉토리 구조 유지를 위한 경로 처리
    clean_path = relative_path.strip('/')
    
    if not clean_path:
        filename = "index"
        sub_dir = ""
    else:
        parts = clean_path.split('/')
        parts = [p for p in parts if p]
        safe_parts = [re.sub(r'[^a-zA-Z0-9가-힣_\-]', '_', p) for p in parts]
        
        if not safe_parts:
            filename = "index"
            sub_dir = ""
        else:
            filename = safe_parts[-1]
            if len(safe_parts) > 1:
                sub_dir = os.path.join(*safe_parts[:-1])
            else:
                sub_dir = ""

    if len(filename) > 100: filename = filename[:100]

    full_dir_path = os.path.join(save_dir, sub_dir)
    if sub_dir and not os.path.exists(full_dir_path):
        os.makedirs(full_dir_path)

    base_name = filename
    counter = 1
    save_path = os.path.join(full_dir_path, f"{filename}.md")
    
    while os.path.exists(save_path):
        filename = f"{base_name}_{counter}"
        save_path = os.path.join(full_dir_path, f"{filename}.md")
        counter += 1
    
    # 쉘 스크립트 실행
    try:
        # stdout/stderr를 PIPE로 캡처하여 터미널이 지저분해지지 않게 함
        result = subprocess.run(
            [CONVERTER_SCRIPT, url, save_path],
            capture_output=True,
            text=True,
            timeout=CONVERSION_TIMEOUT
        )
        
        if result.returncode == 0 and os.path.exists(save_path):
            display_path = os.path.join(sub_dir, f"{filename}.md")
            return True, display_path
        else:
            return False, f"Script Error (Exit {result.returncode})"
            
    except subprocess.TimeoutExpired:
        return False, "Timeout"
    except Exception as e:
        return False, f"Exec Err: {str(e)[:20]}"
            
    return False, "Failed"

def process_batch(url_list, session_dir, base_prefix, attempt=0):
    total = len(url_list)
    success_count = 0
    failed_items = [] # (url, msg) 튜플 리스트

    step_title = "Markdown 변환" if attempt == 0 else f"재시도({attempt}/{MAX_GLOBAL_RETRIES})"
    print(f"\n{C.BOLD}Step 2: {step_title} (대상: {total}개, 병렬: {MAX_WORKERS}){C.END}\n") # 여백 추가
    
    print_progress_bar(0, total, prefix='Progress:', suffix='Start', length=40)

    # 병렬 처리 시작
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # 작업 제출
        future_to_url = {executor.submit(convert_url_to_md, url, session_dir, base_prefix): url for url in url_list}
        
        completed_count = 0
        try:
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    is_success, msg = future.result()
                    
                    if is_success:
                        success_count += 1
                        # 병렬 처리 시에는 개별 대기(sleep) 제거하여 속도 향상
                    else:
                        failed_items.append((url, msg))
                except Exception as e:
                    failed_items.append((url, f"Err: {str(e)}"))
                
                completed_count += 1
                print_progress_bar(completed_count, total, prefix='Progress:', suffix=f'({completed_count}/{total})', length=40)

        except KeyboardInterrupt:
            print(f"\n\n  {C.YELLOW}⚠️  사용자에 의해 중단되었습니다. 작업을 정리 중...{C.END}")
            # 실행 중인 작업 취소 시도
            executor.shutdown(wait=False, cancel_futures=True)
            
            # 처리되지 않은(또는 중단된) URL들을 실패 목록에 추가
            processed_urls = set(url for f in future_to_url if f.done() for url in [future_to_url[f]])
            for url in url_list:
                if url not in processed_urls:
                    failed_items.append((url, "Stopped by user"))
            
            return success_count, failed_items, True # 중단 여부(True) 반환
            
    return success_count, failed_items, False

if __name__ == "__main__":
    # 1. URL 입력 및 설정
    TARGET_URL_LIST = get_target_url()
    
    if TARGET_URL_LIST == ['EXIT']:
        sys.exit(10) # 쉘 스크립트에 종료 신호 전달
    
    # 설정된 Limit 사용
    LIMIT = DEFAULT_LIMIT
    
    print(f"\n{C.GREEN}총 {len(TARGET_URL_LIST)}개의 사이트 작업을 시작합니다.{C.END}")

    for idx, TARGET_URL in enumerate(TARGET_URL_LIST):
        print(f"\n{C.CYAN}" + "="*60)
        print(f" 🚀  Site {idx+1}/{len(TARGET_URL_LIST)}: {C.BOLD}{TARGET_URL}{C.END}")
        print("="*60 + f"{C.END}\n")

        target_path = urlparse(TARGET_URL).path.rstrip('/')
        BASE_PREFIX = os.path.dirname(target_path)
        
        # 2. 저장 폴더 생성
        SESSION_DIR = make_session_dir(TARGET_URL)
        
        # 3. URL 수집
        url_list = get_urls_from_firecrawl(TARGET_URL, LIMIT)

        # 4. 변환 실행 및 재시도 로직
        if url_list:
            print(f"\n{C.BOLD}Processing Start...{C.END}")
            print(f"  Path: {SESSION_DIR}")
            print("\n") # 여백 추가
            
            current_urls = url_list
            final_failed_items = []
            total_initial_count = len(url_list)

            for attempt in range(MAX_GLOBAL_RETRIES + 1):
                # 변환 수행
                success_cnt, failed_items, is_interrupted = process_batch(current_urls, SESSION_DIR, BASE_PREFIX, attempt)
                
                final_failed_items = failed_items # 현재 회차 실패 목록
                
                # 실패가 없거나 사용자가 중단한 경우 루프 종료
                if not failed_items or is_interrupted:
                    break
                
                # 다음 루프를 위해 실패한 URL만 추출
                current_urls = [item[0] for item in failed_items]
                
                if attempt < MAX_GLOBAL_RETRIES:
                    # 재시도 URL 파일 기록 (덮어쓰기)
                    with open("retry_urls.txt", "w", encoding="utf-8") as f:
                        for r_url in current_urls:
                            f.write(f"{r_url}\n")
                    
                    wait_time = 2 + (attempt * 3) # 2초, 5초, 8초, 11초... 점진적 증가
                    print(f"\n{C.YELLOW}⚠️  {len(current_urls)} pages failed. Retrying in {wait_time}s... (Saved to retry_urls.txt){C.END}")
                    time.sleep(wait_time)
            
            # 최종 결과 출력
            real_success_count = total_initial_count - len(final_failed_items)
            
            print(f"\n{C.CYAN}" + "-"*60)
            print(f"  Site {idx+1} Completed.")
            print(f"  Success: {real_success_count} / {total_initial_count}")
            print(f"  Storage: {SESSION_DIR}")
            
            if final_failed_items:
                print("-" * 60)
                print(f"  {C.RED}Failed Completely ({len(final_failed_items)}):{C.END}")
                # 최종 실패 목록 파일에 기록
                with open("retry_urls.txt", "w", encoding="utf-8") as f:
                    for fail_url, reason in final_failed_items:
                        print(f"  - [{reason}] {fail_url}")
                        f.write(f"{fail_url}\n")
                print(f"  {C.RED}Create retry_urls.txt{C.END}")
            
            print("-" * 60 + f"{C.END}\n")
            
        else:
            print(f"\n{C.YELLOW}Warning: No URLs found to convert.{C.END}")
    
    print(f"\n{C.GREEN}✨ 모든 작업이 완료되었습니다! ({len(TARGET_URL_LIST)}개 사이트){C.END}\n")