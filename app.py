import streamlit as st
from streamlit_folium import st_folium

from src.google_places import get_top_places_with_reviews
from src.llm_analyzer import analyze_batch
from src.map_builder import build_map, export_csv, export_kml
from src.route_optimizer import optimize_route

st.set_page_config(page_title="🗺️ AI 맛집 추천 지도", page_icon="🗺️", layout="wide")

try:
    google_api_key = st.secrets["GOOGLE_MAPS_API_KEY"]
    openai_api_key = st.secrets["OPENAI_API_KEY"]
except (KeyError, FileNotFoundError):
    st.error("⚠️ API 키가 설정되지 않았습니다. .streamlit/secrets.toml을 확인해주세요.")
    st.stop()

if "analyzed_places" not in st.session_state:
    st.session_state.analyzed_places = None
if "route" not in st.session_state:
    st.session_state.route = None

st.sidebar.title("🔍 검색 설정")

query = st.sidebar.text_input("검색어", placeholder="오사카 라멘, 강남 데이트 코스")

REGIONS = {
    "오사카": (34.6937, 135.5023),
    "도쿄": (35.6762, 139.6503),
    "교토": (35.0116, 135.7681),
    "서울": (37.5665, 126.9780),
    "부산": (35.1796, 129.0756),
    "직접 입력": None,
}

region = st.sidebar.selectbox("지역", list(REGIONS.keys()))

if region == "직접 입력":
    lat = st.sidebar.number_input("위도", value=35.6762, format="%.4f")
    lng = st.sidebar.number_input("경도", value=139.6503, format="%.4f")
else:
    lat, lng = REGIONS[region]

radius = st.sidebar.slider("검색 반경 (km)", min_value=1, max_value=10, value=5)
count = st.sidebar.slider("추천 개수", min_value=3, max_value=10, value=5)
transport = st.sidebar.radio("이동 수단", ["🚶 도보", "🚗 차량"])

search_clicked = st.sidebar.button(
    "🔍 맛집 찾기", type="primary", use_container_width=True
)

if search_clicked:
    if not query:
        st.sidebar.warning("⚠️ 검색어를 입력해주세요.")
    else:
        try:
            with st.spinner("AI가 리뷰를 분석하고 있습니다... (약 10-20초)"):
                places_with_reviews = get_top_places_with_reviews(
                    query, lat, lng, top_n=count, radius=radius * 1000, api_key=google_api_key
                )

                if not places_with_reviews:
                    st.warning("검색 결과가 없습니다. 다른 검색어나 지역을 시도해주세요.")
                    st.session_state.analyzed_places = None
                    st.session_state.route = None
                else:
                    analyzed = analyze_batch(places_with_reviews, api_key=openai_api_key)

                    mode = "walking" if transport == "🚶 도보" else "driving"
                    route = optimize_route(analyzed, mode=mode)

                    st.session_state.analyzed_places = analyzed
                    st.session_state.route = route

                    if route and route.total_distance_km > 10:
                        st.info("📍 장소들이 넓게 분포되어 있습니다. 동선이 길어질 수 있어요.")
        except Exception as e:
            st.error(f"❌ 오류가 발생했습니다: {str(e)}")

if st.session_state.analyzed_places is None:
    st.markdown(
        """
## 🗺️ AI 맛집 추천 지도

Google Maps 리뷰를 AI가 분석하여 **진짜 맛집**을 찾아드립니다.

### 사용 방법
1. 왼쪽에서 검색어와 지역을 선택하세요
2. "맛집 찾기" 버튼을 클릭하세요
3. AI가 리뷰를 분석하고 최적 동선을 추천합니다

### 특징
- 🎯 관광객 함정 탐지
- 📊 리뷰 기반 품질 점수
- 🗺️ 최적 방문 동선
- 📥 Google Maps / KML 내보내기
"""
    )
else:
    analyzed_places = st.session_state.analyzed_places
    route = st.session_state.route

    map_obj = build_map(analyzed_places, route=route)
    st_folium(map_obj, use_container_width=True, height=500)

    if route and route.total_distance_km > 0:
        st.info(
            f"📍 총 거리: {route.total_distance_km:.1f}km | "
            f"⏱️ 예상 소요 시간: {route.estimated_time_minutes:.0f}분"
        )

    st.subheader("🏆 추천 결과")
    for place in analyzed_places:
        score = place.analysis.overall_score
        if score >= 80:
            badge = "🟢"
        elif score >= 60:
            badge = "🟡"
        else:
            badge = "🔴"

        with st.expander(f"{badge} {place.name} ({score}점)"):
            if place.analysis.is_tourist_trap:
                st.warning("⚠️ 관광객 함정 주의!")
            st.write(place.analysis.summary)
            if place.analysis.recommended_dishes:
                st.write(
                    f"🍽️ **추천 메뉴**: {', '.join(place.analysis.recommended_dishes)}"
                )
            st.write(f"⭐ {place.rating}점 ({place.user_rating_count}개 리뷰)")
            st.link_button("📍 Google Maps에서 보기", place.google_maps_uri)

    st.subheader("📥 내보내기")
    col1, col2, col3 = st.columns(3)

    with col1:
        if route and route.google_maps_url:
            st.link_button("📍 Google Maps에서 열기", route.google_maps_url)

    with col2:
        kml_data = export_kml(analyzed_places)
        st.download_button(
            "📥 KML 다운로드",
            kml_data,
            "restaurants.kml",
            "application/vnd.google-earth.kml+xml",
        )

    with col3:
        csv_data = export_csv(analyzed_places)
        st.download_button(
            "📥 CSV 다운로드",
            csv_data,
            "restaurants.csv",
            "text/csv",
        )
