# -*- coding: utf-8 -*-
import streamlit as st
import time
import os
from agents.orchestrator import Orchestrator

# 페이지 기본 설정 (와이드 모드, 탭 타이틀 및 아이콘)
st.set_page_config(
    page_title="Shopping Assistant Agent",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 1. 프리미엄 커스텀 CSS 디자인 주입
CUSTOM_CSS = """
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Noto+Sans+KR:wght@300;400;700&display=swap" rel="stylesheet">
<style>
    /* 전체 폰트 및 배경 설정 */
    html, body, [class*="css"], .stApp {
        font-family: 'Outfit', 'Noto Sans KR', sans-serif;
    }
    
    /* 타이틀 영역 스타일 */
    .title-container {
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        padding: 30px;
        border-radius: 16px;
        color: white;
        margin-bottom: 25px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.1);
        text-align: center;
    }
    .title-container h1 {
        font-size: 2.5rem;
        font-weight: 800;
        margin: 0;
        letter-spacing: -1px;
    }
    .title-container p {
        font-size: 1.1rem;
        opacity: 0.9;
        margin-top: 8px;
        font-weight: 300;
    }

    /* 에이전트 모니터링 카드 */
    .agent-panel {
        background-color: #f8fafc;
        border-radius: 16px;
        padding: 20px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05);
        height: 100%;
    }
    .agent-panel-header {
        font-size: 1.3rem;
        font-weight: 700;
        color: #1e293b;
        border-bottom: 2px solid #3b82f6;
        padding-bottom: 10px;
        margin-bottom: 15px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    
    /* 스텝별 상태 배지 */
    .step-badge {
        padding: 4px 10px;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        display: inline-block;
    }
    .badge-running {
        background-color: #dbeafe;
        color: #1e40af;
        border: 1px solid #bfdbfe;
        animation: pulse 1.5s infinite ease-in-out;
    }
    .badge-complete {
        background-color: #dcfce7;
        color: #166534;
        border: 1px solid #bbf7d0;
    }
    .badge-failed {
        background-color: #fee2e2;
        color: #991b1b;
        border: 1px solid #fecaca;
    }
    .badge-pending {
        background-color: #f1f5f9;
        color: #64748b;
        border: 1px solid #cbd5e1;
    }
    
    /* 펄스 애니메이션 */
    @keyframes pulse {
        0% { opacity: 0.6; }
        50% { opacity: 1; }
        100% { opacity: 0.6; }
    }

    /* 에이전트 단계별 카드 */
    .agent-step-card {
        background: white;
        border-radius: 12px;
        padding: 15px;
        margin-bottom: 12px;
        border-left: 4px solid #cbd5e1;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        transition: all 0.3s ease;
    }
    .agent-step-card.running {
        border-left-color: #3b82f6;
        background-color: #f0f7ff;
    }
    .agent-step-card.complete {
        border-left-color: #10b981;
    }
    .agent-step-card.failed {
        border-left-color: #ef4444;
    }
    .agent-step-card-title {
        font-weight: 700;
        font-size: 0.95rem;
        color: #334155;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .agent-step-card-detail {
        font-size: 0.85rem;
        color: #64748b;
        margin-top: 6px;
        line-height: 1.4;
    }

    /* 채팅 말풍선 데코레이션 */
    .user-bubble {
        background-color: #2563eb;
        color: white;
        padding: 12px 16px;
        border-radius: 16px 16px 0px 16px;
        margin-bottom: 10px;
        max-width: 80%;
        margin-left: auto;
        box-shadow: 0 2px 8px rgba(37,99,235,0.2);
    }
    .bot-bubble {
        background-color: white;
        color: #1e293b;
        padding: 12px 16px;
        border-radius: 16px 16px 16px 0px;
        margin-bottom: 10px;
        max-width: 80%;
        border: 1px solid #e2e8f0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.02);
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# 2. 오케스트레이터 및 세션 초기화
if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = Orchestrator()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "안녕하세요! 저는 지능형 쇼핑 도우미 에이전트입니다. 원하시는 상품군, 예산, 용도를 말씀해주시면 다양한 판매처의 실구매가 계산 및 실제 소비자 리뷰를 종합 분석하여 가장 적합한 제품을 추천해 드릴게요! 🛍️\n\n*(예: 100만원 이하 대학생용 가벼운 노트북 추천해줘)*"}
    ]

# 현재 파이프라인의 에이전트 단계별 실시간 로그/상태를 담기 위한 세션 변수
if "pipeline_logs" not in st.session_state:
    st.session_state.pipeline_logs = []

if "current_active_step" not in st.session_state:
    st.session_state.current_active_step = None

# 헤더 그리기
st.markdown(
    '<div class="title-container">'
    '<h1>🤖 AI Shopping Assistant Agent</h1>'
    '<p>의도 파싱 → 상품 검색 → 가격 비교 → 리뷰 RAG 요약 → 최종 추천 랭킹 멀티 에이전트 시스템</p>'
    '</div>',
    unsafe_allow_html=True
)

# 좌측/우측 레이아웃 설계 (챗봇 vs 에이전트 모니터링 패널)
col_chat, col_agent = st.columns([6, 4], gap="large")

# 에이전트 단계 정의 및 초기 렌더링을 위한 딕셔너리
AGENT_STEPS = {
    "IntentParsing": {"title": "🔍 의도 파싱 에이전트 (Orchestrator)", "desc": "사용자 발화 속 예산/태그 분석 및 되묻기 판단"},
    "SearchAgent": {"title": "📦 상품 검색 에이전트 (Search Worker)", "desc": "요구조건에 부합하는 카테고리 내 상품 후보 필터링"},
    "PriceAgent": {"title": "💳 가격 분석 에이전트 (Price Worker)", "desc": "판매처별 기본가, 쿠폰, 카드 할인 즉시 적용 계산"},
    "ReviewAgent": {"title": "✍️ 리뷰 RAG 에이전트 (Review Worker)", "desc": "ChromaDB를 연동하여 실제 리뷰 장단점 및 감성 분류 요약"},
    "RecommendAgent": {"title": "🏆 최종 추천 에이전트 (Ranker)", "desc": "가격, 평점, 태그 매칭도를 가중 합산하여 랭킹 및 리포트 도출"}
}

# 3. 우측 에이전트 모니터링 패널 그리기
with col_agent:
    st.markdown('<div class="agent-panel-header">⛓️ Multi-Agent Workflow Monitor</div>', unsafe_allow_html=True)
    
    # 실시간 모니터링 카드를 그릴 플레이스홀더 선언
    monitor_placeholder = st.empty()
    
    def render_monitor(logs):
        logs_dict = {log["step"]: log for log in logs}
        html_content = ""
        
        for step_id, info in AGENT_STEPS.items():
            step_log = logs_dict.get(step_id)
            
            status_badge = '<span class="step-badge badge-pending">대기</span>'
            card_class = ""
            detail_text = info["desc"]
            
            if step_log:
                status = step_log["status"]
                detail_text = step_log["detail"]
                if status == "Running":
                    status_badge = '<span class="step-badge badge-running">작동 중</span>'
                    card_class = "running"
                elif status == "Complete":
                    status_badge = '<span class="step-badge badge-complete">완료</span>'
                    card_class = "complete"
                elif status in ["Failed", "ClarificationRequired"]:
                    status_badge = '<span class="step-badge badge-failed">오류/보완</span>'
                    card_class = "failed"
                    
            card_html = f"""
            <div class="agent-step-card {card_class}">
                <div class="agent-step-card-title">
                    <span>{info['title']}</span>
                    {status_badge}
                </div>
                <div class="agent-step-card-detail">
                    {detail_text}
                </div>
            </div>
            """
            html_content += card_html
            
        monitor_placeholder.markdown(html_content, unsafe_allow_html=True)

    # 최초 렌더링
    render_monitor(st.session_state.pipeline_logs)

    # ChromaDB 상태 및 설정 요약
    st.markdown("---")
    st.markdown("### 📊 시스템 및 캐싱 엔진 정보")
    has_key = "설정됨 (OpenAI GPT-4o-mini & text-embedding-3-small)" if os.getenv("OPENAI_API_KEY") else "미설정 (로컬 CPU 모의 모드로 대체)"
    st.info(f"🔑 **OPENAI API KEY**: {has_key}\n\n🗄️ **ChromaDB**: Ephemeral In-Memory Vector Store 로드 완료\n\n🏷️ **주요 모의 품목**: 노트북 제품군 (LG Gram, 맥북 에어, 삼성 갤럭시북, 레노버 등 6종 완벽 매핑)")

# 4. 좌측 대화 인터페이스 그리기
with col_chat:
    # 이전 대화 렌더링
    chat_container = st.container(height=500)
    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                st.markdown(f'<div class="user-bubble">{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="bot-bubble">{msg["content"]}</div>', unsafe_allow_html=True)

    # 파이프라인 진행 상태 콜백 함수
    def update_pipeline_state(step_name, status, detail, logs):
        st.session_state.pipeline_logs = logs
        # 플레이스홀더를 통해 실시간으로 우측 화면 업데이트
        render_monitor(logs)
        # 단계 전환 시 극적인 시각 효과를 위해 0.8초 딜레이 부여
        time.sleep(0.8)

    # 사용자 입력창
    if prompt := st.chat_input("원하는 노트북 예산과 사용 목적을 적어주세요. (예: 100만원 이하 가성비 좋은 사무용 노트북)"):
        # 사용자 질문 추가
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # 화면 갱신
        st.rerun()

    # 메시지 리스트에 마지막 메시지가 user인 경우 에이전트 실행 유도
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
        user_query = st.session_state.messages[-1]["content"]
        
        # 에이전트 실행 상태 플레이스홀더
        with chat_container:
            with st.spinner("🤖 쇼핑 도우미 에이전트들이 협업하여 데이터를 수집/분석하고 있습니다..."):
                # 파이프라인 콜백을 동반하여 실행
                pipeline_result = st.session_state.orchestrator.run_pipeline(
                    query=user_query,
                    on_step_callback=update_pipeline_state
                )
                
                # 결과 확인 및 응답
                if pipeline_result["status"] == "success":
                    answer = pipeline_result["report"]
                elif pipeline_result["status"] == "clarification_required":
                    answer = pipeline_result["message"]
                elif pipeline_result["status"] == "no_results":
                    answer = pipeline_result["message"]
                else:
                    answer = "요청을 처리하는 도중 문제가 발생했습니다. 검색 조건을 다시 한 번 확인해 주세요."
                
                # 에이전트 응답 추가
                st.session_state.messages.append({"role": "assistant", "content": answer})
        
        # 화면 최종 갱신
        st.rerun()
