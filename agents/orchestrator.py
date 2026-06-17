# -*- coding: utf-8 -*-
import os
import re
import json
import sys
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

# Windows 콘솔 인코딩 에러 방지
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

from agents.search_agent import SearchAgent
from agents.price_agent import PriceAgent
from agents.review_agent import ReviewAgent
from agents.recommend_agent import RecommendAgent

class Orchestrator:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        if self.api_key:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                openai_api_key=self.api_key
            )
            print("[Orchestrator] LLM (gpt-4o-mini)을 로드했습니다.")
        else:
            self.llm = None
            print("[Orchestrator] OpenAI API Key가 없어 Rule-based 파서로 동작합니다.")
            
        self.search_agent = SearchAgent()
        self.price_agent = PriceAgent()
        self.review_agent = ReviewAgent()
        self.recommend_agent = RecommendAgent()

    def parse_query(self, query: str) -> dict:
        """
        사용자의 자연어 쿼리에서 검색 조건(카테고리, 예산, 연산자, 태그)을 추출합니다.
        """
        print(f"[Orchestrator] 쿼리 분석 시작: '{query}'")
        
        # 1. LLM 분석 시도
        if self.llm:
            try:
                system_prompt = (
                    "사용자의 대화에서 상품 검색 조건을 추출하여 JSON 형식으로 응답하세요.\n"
                    "반드시 아래 지정된 JSON 스키마만 반환해야 합니다. 다른 설명은 배제하세요.\n\n"
                    "JSON 스키마:\n"
                    "{{\n"
                    '  "category": "노트북" (사용자가 언급한 상품군, 기본값은 "노트북"),\n'
                    '  "budget": 1000000 (예산을 정수형(원)으로 파싱, 언급 없으면 null),\n'
                    '  "budget_operator": ">=" 또는 "<=" (사용자가 "이상", "초과", "비싼", "넘는", "부터" 등을 의미하면 ">=", "이하", "안으로", "미만", "적당한" 등을 의미하면 "<=". 기본값은 "<="),\n'
                    '  "tags": ["태그1", "태그2"] (사용자의 요구조건/용도 매칭. 후보 태그: "사무용", "휴대용", "인강용", "가벼움", "화질좋음", "갤럭시연동", "무난함", "가성비", "저렴함", "디자인", "배터리최강", "성능최상", "OS적응필요", "게이밍", "고성능", "가성비게이밍", "무거움", "OLED화질", "고성능사무용", "고급스러움" 중 적절한 것 선택. 없으면 빈 리스트)\n'
                    "}}"
                )
                
                prompt = ChatPromptTemplate.from_messages([
                    ("system", system_prompt),
                    ("user", f"사용자 질의: {query}")
                ])
                
                chain = prompt | self.llm
                response = chain.invoke({})
                
                match = re.search(r"\{.*\}", response.content, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(0))
                    # 유효성 보장
                    return {
                        "category": parsed.get("category", "노트북"),
                        "budget": parsed.get("budget"),
                        "budget_operator": parsed.get("budget_operator", "<="),
                        "tags": parsed.get("tags", [])
                    }
            except Exception as e:
                print(f"[Orchestrator] LLM 쿼리 파싱 실패 ({e}). Rule-based 파서로 대체합니다.")

        # 2. Rule-based 파서 (Fallback)
        return self._parse_query_rule_based(query)

    def _parse_query_rule_based(self, query: str) -> dict:
        """
        정규식 및 키워드 매칭을 이용한 조건 파서 (API Key 미동작 대비)
        """
        category = "노트북" # 기본값
        budget = None
        budget_operator = "<="
        tags = []
        
        # 예산 파싱 (예: 100만원, 100만, 80만원, 1.200.000원 등)
        # 만원 단위 매칭
        man_won_match = re.search(r"(\d+(\.\d+)?)\s*만\s*원?", query)
        if man_won_match:
            val = float(man_won_match.group(1))
            budget = int(val * 10000)
        else:
            # 일반 숫자 매칭 (예: 1000000원)
            num_match = re.search(r"(\d{5,10})\s*원?", query)
            if num_match:
                budget = int(num_match.group(1))
                
        # 예산 연산자 판단 (이상/이하)
        if any(kw in query for kw in ["이상", "초과", "비싼", "넘는", "부터"]):
            budget_operator = ">="
        else:
            budget_operator = "<="
                
        # 태그 매칭 규칙
        tag_rules = {
            "가벼움": ["가볍", "무게", "휴대", "무겁지"],
            "사무용": ["사무", "오피스", "문서", "엑셀", "코딩"],
            "인강용": ["인강", "동영상", "인터넷강의", "강의", "수업"],
            "가성비": ["가성비", "저렴", "싸고", "싼"],
            "게이밍": ["게임", "게이밍", "배그", "롤", "오버워치", "3D"],
            "화질좋음": ["화질", "액정", "디스플레이", "OLED", "아몰레드", "화면"],
            "디자인": ["디자인", "이쁜", "예쁜", "디자인이", "맥북", "감성"],
            "배터리최강": ["배터리", "충전", "조퇴"]
        }
        
        for tag, keywords in tag_rules.items():
            for kw in keywords:
                if kw in query:
                    tags.append(tag)
                    break
                    
        return {
            "category": category,
            "budget": budget,
            "budget_operator": budget_operator,
            "tags": list(set(tags))
        }

    def run_pipeline(self, query: str, on_step_callback=None) -> dict:
        """
        분석 -> 검색 -> 가격 비교 -> 리뷰 RAG -> 추천 랭킹 파이프라인을 실행합니다.
        on_step_callback: 각 단계 완료 시 상태 업데이트를 위한 콜백 함수
        """
        logs = []
        
        def log_step(step_name, status, detail=""):
            log_entry = {"step": step_name, "status": status, "detail": detail}
            logs.append(log_entry)
            if on_step_callback:
                on_step_callback(step_name, status, detail, logs)
            print(f"[{step_name}] {status}: {detail}")

        # Step 1: 의도 파싱
        log_step("IntentParsing", "Running", "사용자 질의에서 예산, 카테고리, 용도를 추출 중입니다...")
        criteria = self.parse_query(query)
        op = criteria.get("budget_operator", "<=")
        op_str = "이상" if op == ">=" else "이하"
        budget_str = f"{criteria.get('budget'):,}원 {op_str}" if criteria.get("budget") else "제한 없음"
        tags_str = ", ".join(criteria.get("tags")) if criteria.get("tags") else "지정 없음"
        log_step("IntentParsing", "Complete", f"추출 조건 - 카테고리: {criteria.get('category')}, 예산: {budget_str}, 태그: {tags_str}")

        # 모호성 검사 (검색 중단 및 되묻기가 필요한 상황)
        # 예: 카테고리가 모호하거나, 예산/태그 둘 다 정보가 아예 없는 경우
        if not criteria.get("budget") and not criteria.get("tags"):
            log_step("PipelineStatus", "ClarificationRequired", "예산이나 원하시는 용도(가벼운 것, 게이밍 등)를 입력해주시면 더 정확하게 찾아드릴 수 있습니다.")
            return {
                "status": "clarification_required",
                "criteria": criteria,
                "logs": logs,
                "message": "용도(사무용, 게이밍, 휴대용 등)나 원하시는 예산 범위를 조금 더 자세히 말씀해 주시겠어요? (예: '100만원 이하 가성비 노트북')"
            }

        # Step 2: 상품 검색
        log_step("SearchAgent", "Running", f"예산 {budget_str} 내 {criteria.get('category')} 제품군을 검색하고 있습니다...")
        search_res = self.search_agent.run(criteria)
        candidates = search_res.get("candidates", [])
        if not candidates:
            log_step("SearchAgent", "Failed", "조건에 맞는 상품이 존재하지 않습니다.")
            return {
                "status": "no_results",
                "criteria": criteria,
                "logs": logs,
                "message": "죄송합니다. 현재 조건(예산/태그)에 맞는 노트북 후보를 찾지 못했습니다. 예산을 늘리거나 다른 키워드로 검색해 보세요."
            }
        names = ", ".join([c["name"] for c in candidates])
        log_step("SearchAgent", "Complete", f"후보 상품 {len(candidates)}종 발견: {names}")

        # Step 3: 가격 분석
        log_step("PriceAgent", "Running", "판매처별 가격 비교 및 할인 프로모션(쿠폰/카드)을 계산 중입니다...")
        price_res = self.price_agent.run(search_res)
        log_step("PriceAgent", "Complete", "모든 후보군의 실구매 최저가 산출 완료.")

        # Step 4: 리뷰 분석 및 RAG
        log_step("ReviewAgent", "Running", "각 후보 상품의 수천 건의 리뷰 분석 및 RAG 기반 요약 생성 중...")
        # 사용자 쿼리를 키워드로 전달하여 관련 리뷰 매칭 유도
        kw_query = " ".join(criteria.get("tags", []))
        review_res = self.review_agent.run(price_res, kw_query)
        log_step("ReviewAgent", "Complete", "상품별 긍정/부정 비율 및 핵심 장단점 요약 로드 완료.")

        # Step 5: 추천 랭킹 & 최종 리포트
        log_step("RecommendAgent", "Running", "가격(40%) + 평점(35%) + 조건(25%) 가중치를 합산하여 최종 추천안을 생성 중입니다...")
        recommend_res = self.recommend_agent.run(review_res, criteria)
        log_step("RecommendAgent", "Complete", "종합 1~3순위 산출 및 분석 추천 보고서 생성 완료.")

        log_step("PipelineStatus", "Finished", "모든 멀티 에이전트 태스크가 완료되었습니다.")

        return {
            "status": "success",
            "criteria": criteria,
            "ranked_candidates": recommend_res.get("ranked_candidates", []),
            "report": recommend_res.get("report", ""),
            "logs": logs
        }

if __name__ == "__main__":
    # 간단 테스트
    orchestrator = Orchestrator()
    res = orchestrator.run_pipeline("100만원 이하 가볍고 성능 좋은 노트북 추천해줘")
    print("\n=== 최종 리포트 ===")
    print(res.get("report"))
