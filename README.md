# 🗺️ AI 맛집 추천 지도

Google Maps 리뷰를 AI가 분석하여 관광객 함정을 피하고 진짜 맛집을 찾아주는 웹 서비스입니다.

## 주요 기능

- 🎯 **관광객 함정 탐지**: AI가 리뷰 패턴을 분석하여 관광객 대상 가게를 식별
- 📊 **품질 점수**: 리뷰 내용 기반 0-100점 스코어링
- 🗺️ **최적 동선**: TSP 알고리즘으로 방문 순서 최적화
- 📥 **내보내기**: Google Maps URL, KML, CSV 지원

## 지원 지역

- 🇯🇵 일본: 오사카, 도쿄, 교토
- 🇰🇷 한국: 서울, 부산
- 직접 좌표 입력 가능

## 설치 방법

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. API 키 설정

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

`.streamlit/secrets.toml` 파일을 열어 API 키를 입력하세요:

```toml
GOOGLE_MAPS_API_KEY = "your-actual-google-maps-api-key"
OPENAI_API_KEY = "your-actual-openai-api-key"
```

### 3. API 키 발급 방법

#### Google Maps API
1. [Google Cloud Console](https://console.cloud.google.com/) 접속
2. 새 프로젝트 생성
3. "Maps Platform" → "API 및 서비스" → API 키 생성
4. 다음 API 활성화:
   - Places API (New)
   - Routes API (선택사항)
5. 빌링 계정 연결 (월 $200 무료 크레딧 제공, 실제 과금 없음)

#### OpenAI API
1. [OpenAI Platform](https://platform.openai.com/) 접속
2. API 키 생성
3. GPT-4o-mini 사용 (분석 1건당 약 $0.001)

### 4. 실행

```bash
streamlit run app.py
```

브라우저에서 `http://localhost:8501` 접속

## 사용 방법

1. 왼쪽 사이드바에서 검색어 입력 (예: "오사카 라멘", "강남 데이트")
2. 지역과 검색 반경 선택
3. "🔍 맛집 찾기" 클릭
4. AI 분석 결과 확인 (약 10-20초 소요)
5. 지도에서 추천 장소 확인
6. Google Maps URL 또는 KML/CSV로 내보내기

## 비용 안내

| 항목 | 무료 한도 | 예상 비용 |
|------|-----------|-----------|
| Google Places 검색 | ~1,000회/월 | $0 (무료 크레딧 내) |
| Google Places 리뷰 | ~1,000회/월 | $0 (무료 크레딧 내) |
| OpenAI GPT-4o-mini | 사용량 비례 | ~$0.01/검색 |

월 500회 검색 기준 약 $5 이하로 운영 가능합니다.

## 기술 스택

- **프레임워크**: Streamlit
- **지도**: Folium + streamlit-folium
- **AI**: OpenAI GPT-4o-mini (리뷰 분석)
- **동선 최적화**: python-tsp (TSP 알고리즘)
- **API**: Google Places API (New)
- **데이터 모델**: Pydantic v2

## Streamlit Cloud 배포

1. GitHub에 코드 푸시
2. [Streamlit Cloud](https://share.streamlit.io/) 접속
3. 레포지토리 연결
4. Secrets 설정 (Settings → Secrets에 secrets.toml 내용 입력)
5. 배포 완료

## 라이선스

MIT
