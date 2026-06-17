# -*- coding: utf-8 -*-
import os
import re
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from utils.db_helper import get_db_helper

class ReviewAgent:
    def __init__(self, products=None):
        # DB 헬퍼 초기화 및 데이터 적재
        self.db_helper = get_db_helper(products)
        self.api_key = os.getenv("OPENAI_API_KEY")
        
        if self.api_key:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                openai_api_key=self.api_key
            )
            print("[ReviewAgent] LLM (gpt-4o-mini)을 로드했습니다.")
        else:
            self.llm = None
            print("[ReviewAgent] OpenAI API Key가 없어 Fallback 모드로 작동합니다.")

    def run(self, price_results: dict, user_query: str = "") -> dict:
        """
        후보 상품별 리뷰를 RAG(또는 단순 요약)하여 장단점 및 감성 비율을 분석합니다.
        """
        print("[ReviewAgent] 리뷰 분석 및 RAG 요약 시작...")
        
        candidates = price_results.get("candidates", [])
        updated_candidates = []
        
        for item in candidates:
            pid = item["id"]
            p_name = item["name"]
            
            # 1. 해당 상품에 대한 리뷰 전체 조회
            reviews = self.db_helper.get_all_reviews(pid)
            if not reviews:
                # DB에 적재가 안 되었을 경우에 대한 Fallback으로 mock_data의 원본 직접 조회
                reviews = item.get("reviews", [])
                
            # 2. 관련 리뷰 RAG 검색 (사용자 쿼리가 있을 경우)
            relevant_reviews = []
            if user_query and len(reviews) > 0:
                # 사용자의 용도/조건 쿼리와 매칭되는 리뷰 5개 추출
                relevant_reviews = self.db_helper.search_reviews(pid, user_query, k=5)
                
            # 3. 요약 및 감성 분석 수행
            analysis = self._analyze_reviews(p_name, reviews, relevant_reviews)
            
            item_copy = item.copy()
            item_copy["review_analysis"] = analysis
            updated_candidates.append(item_copy)
            
        print(f"[ReviewAgent] 총 {len(updated_candidates)}개 상품의 리뷰 분석 완료.")
        return {
            "status": "success",
            "candidates": updated_candidates
        }

    def _analyze_reviews(self, product_name: str, all_reviews: list, relevant_reviews: list) -> dict:
        """
        리뷰 텍스트를 분석하여 긍정/부정 비율, 장단점, 한줄평을 생성합니다.
        """
        reviews_context = "\n".join([f"- {r}" for r in all_reviews[:15]]) # 최대 15개 리뷰만 제공
        rag_context = "\n".join([f"- {r}" for r in relevant_reviews]) if relevant_reviews else ""
        
        if self.llm:
            try:
                system_prompt = (
                    "당신은 상품 리뷰를 공정하고 객관적으로 요약하는 리뷰 분석 에이전트입니다.\n"
                    "주어진 상품의 리뷰를 바탕으로 긍정/부정 감성 비율을 추정하고, 대표적인 장점과 단점, 그리고 한줄평을 작성해 주세요.\n"
                    "반드시 아래 JSON 형식으로만 답변하세요. 다른 설명은 적지 마세요.\n"
                    "{{\n"
                    '  "positive_ratio": 80,\n'
                    '  "negative_ratio": 20,\n'
                    '  "pros": ["장점1", "장점2"],\n'
                    '  "cons": ["단점1", "단점2"],\n'
                    '  "summary": "한줄평 요약"\n'
                    "}}"
                )
                
                user_msg = f"상품명: {product_name}\n\n전체 리뷰 내용:\n{reviews_context}"
                if rag_context:
                    user_msg += f"\n\n사용자 관심사 관련 리뷰:\n{rag_context}"
                    
                prompt = ChatPromptTemplate.from_messages([
                    ("system", system_prompt),
                    ("user", user_msg)
                ])
                
                chain = prompt | self.llm
                response = chain.invoke({})
                
                # 결과 파싱
                import json
                # json 형식만 추출하기 위한 정규식
                match = re.search(r"\{.*\}", response.content, re.DOTALL)
                if match:
                    res_dict = json.loads(match.group(0))
                    # 키 타입 및 범위 보장
                    return {
                        "positive_ratio": int(res_dict.get("positive_ratio", 80)),
                        "negative_ratio": int(res_dict.get("negative_ratio", 20)),
                        "pros": res_dict.get("pros", ["성능이 좋습니다."]),
                        "cons": res_dict.get("cons", ["아쉬운 부분이 있습니다."]),
                        "summary": res_dict.get("summary", "무난한 상품입니다.")
                    }
            except Exception as e:
                print(f"[ReviewAgent] LLM 요약 실패 ({e}). Fallback 데이터로 대체합니다.")
                
        # LLM이 없거나 실패한 경우 정적 Fallback 처리
        return self._get_fallback_analysis(product_name)

    def _get_fallback_analysis(self, product_name: str) -> dict:
        """
        LLM 호출 실패 시 제공하는 모의 데이터 기반 고품질 분석 결과
        """
        fallback_db = {
            "LG Gram 15": {
                "positive_ratio": 82,
                "negative_ratio": 18,
                "pros": ["1.1kg의 역대급 가벼운 무게로 최고의 휴대성 제공", "배터리 수명이 매우 길어 충전기 없이 하루 종일 사용 가능", "다양한 포트가 지원되어 확장성이 뛰어남"],
                "cons": ["부하가 걸리는 작업 시 발열 및 키보드 상단 온도 상승", "외관 재질이 플라스틱 느낌이 강해 다소 약해 보임"],
                "summary": "무게와 휴대성을 극대화하여 대학생 및 외출이 많은 사무직에게 최고의 선택인 노트북"
            },
            "삼성 갤럭시북4": {
                "positive_ratio": 88,
                "negative_ratio": 12,
                "pros": ["AMOLED 디스플레이 적용으로 화질과 색감이 매우 선명함", "삼성 갤럭시 스마트폰/태블릿 간 연동성(Quick Share 등) 극대화", "알루미늄 바디로 고급스럽고 견고한 마감 처리"],
                "cons": ["동급 사양 대비 다소 크고 무거운 고속 충전 어댑터", "1.55kg 무게로 매일 가볍게 들고 다니기에는 다소 묵직함"],
                "summary": "화질과 고급스러운 마감, 그리고 삼성 생태계 연동이 장점인 웰메이드 올라운더 노트북"
            },
            "레노버 아이디어패드 Slim 3": {
                "positive_ratio": 75,
                "negative_ratio": 25,
                "pros": ["매우 저렴한 가격 대비 뛰어난 프로세서 성능 (가성비 종결자)", "도서관이나 조용한 방에서 쓰기 좋은 저소음 쿨링 설계", "PD 충전을 지원하여 무거운 어댑터 대신 보조배터리로 충전 가능"],
                "cons": ["300니트 밝기로 야외나 밝은 창가에서 화면 식별이 조금 어려움", "외장 마감이 올 플라스틱 재질로 내구성이 다소 아쉬움"],
                "summary": "사무, 인터넷 강의, 유튜브 영상 시청 등 라이트한 용도로 쓰기에 최고의 가성비 선택지"
            },
            "Apple 맥북 에어 M3 13": {
                "positive_ratio": 92,
                "negative_ratio": 8,
                "pros": ["M3 칩셋 탑재로 압도적인 성능과 부드러운 멀티태스킹", "팬리스(무소음) 설계로 조용하면서도 발열 제어가 우수함", "하루 이상 거뜬히 가는 최고 수준의 배터리 라이프"],
                "cons": ["외부 포트가 USB-C 2개에 불과해 허브 사용이 필수적임", "맥 OS에 익숙하지 않은 사용자에게는 진입장벽이 있음"],
                "summary": "성능, 배터리, 마감 모든 면에서 타협 없는 완벽함을 자랑하는 울트라북의 교과서"
            },
            "HP 빅터스 15": {
                "positive_ratio": 80,
                "negative_ratio": 20,
                "pros": ["이 가격대에서 최상의 3D 게임 구동 가능 (RTX 4050 탑재)", "144Hz 고주사율 디스플레이로 부드러운 화면 전환", "영상 편집, 3D 캐드 등 무거운 작업도 원활히 수행"],
                "cons": ["2.3kg의 육중한 무게로 휴대하기엔 매우 부담스러움", "게임 실행 시 쿨링팬 소음이 다소 크고 배터리가 빨리 방전됨"],
                "summary": "성능과 게임 구동력에 몰빵하여 데스크탑 대용(시즈모드)으로 쓰기 좋은 가성비 게이밍 기기"
            },
            "ASUS 젠북 14 OLED": {
                "positive_ratio": 89,
                "negative_ratio": 11,
                "pros": ["3K 120Hz OLED 패널을 통해 현실적이고 경이로운 화질 제공", "1.22kg의 가벼운 메탈 바디와 럭셔리한 외장 디자인", "하만카돈 오디오 튜닝으로 스피커 공간감 및 음질 우수"],
                "cons": ["글레어 패널로 인한 빛 반사가 다소 있는 편", "국내 대기업 대비 아쉬운 AS 서비스망"],
                "summary": "초고화질 디스플레이와 얇고 가벼운 무게, 고급스러움을 고루 갖춘 윈도우 프리미엄 노트북"
            }
        }
        
        return fallback_db.get(product_name, {
            "positive_ratio": 80,
            "negative_ratio": 20,
            "pros": ["성능이 준수함", "기본적인 스펙 구성이 잘 되어 있음"],
            "cons": ["특별한 단점은 없으나 무난함"],
            "summary": "무난하게 사용할 수 있는 노트북 제품입니다."
        })

if __name__ == "__main__":
    # 간단 테스트
    from search_agent import SearchAgent
    from price_agent import PriceAgent
    s = SearchAgent()
    p = PriceAgent()
    r = ReviewAgent()
    
    s_res = s.run({"category": "노트북", "budget": 1000000, "tags": []})
    p_res = p.run(s_res)
    r_res = r.run(p_res, "소음")
    for c in r_res["candidates"]:
        print(c["name"], "리뷰 분석:", c["review_analysis"]["summary"])
