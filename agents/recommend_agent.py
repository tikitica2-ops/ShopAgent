# -*- coding: utf-8 -*-
import os
import re
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

class RecommendAgent:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        if self.api_key:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0.3,
                openai_api_key=self.api_key
            )
            print("[RecommendAgent] LLM (gpt-4o-mini)을 로드했습니다.")
        else:
            self.llm = None
            print("[RecommendAgent] OpenAI API Key가 없어 Fallback 모드로 작동합니다.")

    def run(self, review_results: dict, criteria: dict) -> dict:
        """
        리뷰 분석이 완료된 상품들을 스코어링하여 랭킹을 산출하고 추천 리포트를 생성합니다.
        """
        print("[RecommendAgent] 최종 추천 랭킹 및 리포트 생성 시작...")
        
        candidates = review_results.get("candidates", [])
        if not candidates:
            return {
                "status": "success",
                "ranked_candidates": [],
                "report": "조건에 만족하는 추천 대상 상품이 없습니다."
            }
            
        # 1. 스코어 계산을 위한 극값 찾기
        prices = [c["price_analysis"]["min_net_price"] for c in candidates]
        match_scores = [c["match_score"] for c in candidates]
        
        min_price, max_price = min(prices), max(prices)
        min_match, max_match = min(match_scores), max(match_scores)
        
        budget_op = criteria.get("budget_operator", "<=")
        budget_val = criteria.get("budget")
        
        # 자율적 fallback_match 판정 (예산 이상을 찾는데 모든 후보가 예산 미만인 경우)
        fallback_match = False
        if budget_val and budget_op == ">=":
            if all(p < budget_val for p in prices):
                fallback_match = True
        
        scored_candidates = []
        for c in candidates:
            net_price = c["price_analysis"]["min_net_price"]
            rating = c["rating"]
            match_score = c["match_score"]
            
            # 가격 점수 계산
            if max_price == min_price:
                price_score = 100.0
            else:
                if budget_op == ">=":
                    # 예산 이상인 경우: 비쌀수록(더 고급 기종일수록) 높은 점수
                    price_score = ((net_price - min_price) / (max_price - min_price)) * 100.0
                else:
                    # 예산 이하인 경우: 저렴할수록 높은 점수
                    price_score = ((max_price - net_price) / (max_price - min_price)) * 100.0
                
            # 평점 점수 (높을수록 좋음, 만점 5.0 기준)
            rating_score = (rating / 5.0) * 100.0
            
            # 조건 적합도 점수 (높을수록 좋음)
            if max_match == min_match:
                match_score_norm = 100.0
            else:
                match_score_norm = ((match_score - min_match) / (max_match - min_match)) * 100.0
                
            # 종합 점수 (가격 40% + 평점 35% + 조건적합 25%)
            final_score = (price_score * 0.40) + (rating_score * 0.35) + (match_score_norm * 0.25)
            
            c_copy = c.copy()
            c_copy["scores"] = {
                "price_score": round(price_score, 1),
                "rating_score": round(rating_score, 1),
                "match_score_norm": round(match_score_norm, 1),
                "final_score": round(final_score, 1)
            }
            scored_candidates.append(c_copy)
            
        # 스코어 역순 정렬
        scored_candidates.sort(key=lambda x: x["scores"]["final_score"], reverse=True)
        
        # 2. 추천 리포트 생성 (LLM 또는 Fallback)
        report = self._generate_report(scored_candidates[:3], criteria, fallback_match)
        
        return {
            "status": "success",
            "ranked_candidates": scored_candidates,
            "report": report
        }

    def _generate_report(self, top_candidates: list, criteria: dict, fallback_match: bool = False) -> str:
        """
        상위 3개 상품을 대상으로 정밀 추천 리포트를 생성합니다.
        """
        budget_val = criteria.get("budget")
        op = criteria.get("budget_operator", "<=")
        op_str = "이상" if op == ">=" else "이하"
        budget_str = f"{budget_val:,}원 {op_str}" if budget_val else "제한 없음"
        tags_str = ", ".join(criteria.get("tags", [])) if criteria.get("tags") else "선택 안 함"
        
        # 상품 정보를 텍스트 컨텍스트로 구성
        context_lines = []
        for idx, item in enumerate(top_candidates):
            rank = idx + 1
            spec = item["specs"]
            price_analysis = item["price_analysis"]
            review_analysis = item["review_analysis"]
            
            # 쇼핑몰 정보 문자열
            malls_str = ", ".join([f"{m} ({info['net_price']:,}원)" for m, info in price_analysis["malls"].items()])
            
            line = (
                f"{rank}순위: {item['name']} (평점 {item['rating']}/5.0, 최종 스코어 {item['scores']['final_score']}점)\n"
                f" - 스펙: 무게 {spec.get('weight')}, CPU {spec.get('cpu')}, RAM {spec.get('ram')}, 저장용량 {spec.get('storage')}, 디스플레이 {spec.get('display')}\n"
                f" - 실구매 최저가: {price_analysis['best_mall']} 에서 {price_analysis['min_net_price']:,}원 (혜택: {price_analysis['best_mall_details']['description']})\n"
                f" - 판매처별 실구매가: {malls_str}\n"
                f" - 리뷰 감성: 긍정 {review_analysis['positive_ratio']}%, 부정 {review_analysis['negative_ratio']}%\n"
                f" - 리뷰 한줄평: {review_analysis['summary']}\n"
                f" - 주요 장점: {', '.join(review_analysis['pros'])}\n"
                f" - 주요 단점: {', '.join(review_analysis['cons'])}\n"
            )
            context_lines.append(line)
            
        products_context = "\n".join(context_lines)
        
        if self.llm:
            try:
                system_prompt = (
                    "당신은 소비자를 돕는 스마트 쇼핑 가이드 에이전트입니다.\n"
                    "입력된 상위 3가지 후보 상품 리스트와 사용자의 검색 조건을 바탕으로,\n"
                    "구매 결정을 확실하게 도와줄 수 있는 객관적이고 설득력 있는 **최종 구매 추천 리포트**를 작성해 주세요.\n\n"
                    "작성 가이드라인:\n"
                    "1. 친근하고 전문적인 말투(해요체)로 작성하세요.\n"
                    "2. 1순위 추천 상품의 이유를 명확하게 설명하고, 예산 및 요구 조건에 가장 잘 맞는 근거를 제시하세요.\n"
                    "3. 각 순위별 실구매 최저가와 쇼핑몰 정보, 카드/쿠폰 할인 적용 팁을 읽기 쉽게 정리해 주세요.\n"
                    "4. 리뷰 감성과 핵심 장단점을 반드시 포함해 사용자가 단점까지 고려해 현명한 결정을 내리도록 도우세요.\n"
                    "5. Markdown 표나 강조 기호를 활용해 시각적 가독성을 극대화하세요."
                )
                
                if fallback_match:
                    system_prompt += (
                        f"\n\n[중요 지시사항] 사용자는 원래 {budget_str} 이상의 프리미엄 상품군을 원했으나, "
                        "현재 매장(데이터베이스)에 150만원을 초과하는 고가 상품이 없습니다. "
                        "따라서 리포트 첫 머리에 이 사실을 정중하고 친절하게 안내하고(예: '요청하신 150만원 이상의 상품은 존재하지 않아, 현재 보유한 상품 중 최상위 프리미엄 대안 제품들을 추천해 드려요!'), "
                        "현재 추천하는 제품들이 왜 훌륭한 프리미엄 대안이 되는지(디스플레이 품질, 마감, M3 프로세서 등) 설득력 있게 설명해 주세요."
                    )
                
                user_msg = (
                    f"사용자 검색 조건: 예산 {budget_str} / 요구 태그 {tags_str}\n\n"
                    f"추천 대상 상품 정보:\n{products_context}"
                )
                
                prompt = ChatPromptTemplate.from_messages([
                    ("system", system_prompt),
                    ("user", user_msg)
                ])
                
                chain = prompt | self.llm
                response = chain.invoke({})
                return response.content
            except Exception as e:
                print(f"[RecommendAgent] LLM 리포트 생성 실패 ({e}). Fallback 리포트를 사용합니다.")
                
        # LLM 실패 시 마크다운 리포트 Fallback
        return self._get_fallback_report(top_candidates, criteria, fallback_match)

    def _get_fallback_report(self, top_candidates: list, criteria: dict, fallback_match: bool = False) -> str:
        """
        LLM 미작동 시 생성되는 고품질 정적 마크다운 추천 리포트
        """
        budget_val = criteria.get("budget")
        op = criteria.get("budget_operator", "<=")
        op_str = "이상" if op == ">=" else "이하"
        budget_str = f"{budget_val:,}원 {op_str}" if budget_val else "제한 없음"
        tags_str = ", ".join(criteria.get("tags", [])) if criteria.get("tags") else "선택 안 함"
        
        report = f"## 🎁 쇼핑 도우미 에이전트의 최종 추천 리포트\n\n"
        
        if fallback_match:
            report += (
                "> [!NOTE]\n"
                f"> 요청하신 조건인 **{budget_str}**에 부합하는 초고가 프리미엄 노트북이 현재 매장 내에 존재하지 않습니다. "
                "대신 현재 보유한 상품 중 성능이 가장 우수하고 사양이 높은 **최상위 프리미엄 대안 모델**들로 선별하여 추천해 드립니다!\n\n"
            )
        else:
            report += f"안녕하세요! 요청하신 조건(**예산: {budget_str}**, **선호 태그: {tags_str}**)을 바탕으로 가격 비교, 실구매 혜택, 실제 리뷰 만족도를 다각도로 연산하여 도출한 추천 리포트입니다.\n\n"
        
        # 순위 정보 요약 테이블
        report += "| 순위 | 상품명 | 최저가 (판매처) | 평점 | 주요 특징 |\n"
        report += "| :--- | :--- | :--- | :--- | :--- |\n"
        for idx, item in enumerate(top_candidates):
            pa = item["price_analysis"]
            specs = item["specs"]
            report += f"| **{idx+1}위** | {item['name']} | **{pa['min_net_price']:,}원** ({pa['best_mall']}) | ⭐ {item['rating']}/5.0 | {specs['weight']}, {specs['cpu']} |\n"
            
        report += "\n---\n\n"
        
        # 상세 항목
        for idx, item in enumerate(top_candidates):
            rank = idx + 1
            pa = item["price_analysis"]
            ra = item["review_analysis"]
            specs = item["specs"]
            
            report += f"### 🏆 {rank}순위: {item['name']}\n"
            report += f"- **실구매 최저가**: **{pa['min_net_price']:,}원** (판매처: **{pa['best_mall']}**)\n"
            report += f"  - *혜택 내역*: {pa['best_mall_details']['description']}\n"
            report += f"- **핵심 스펙**: 무게 `{specs['weight']}` | CPU `{specs['cpu']}` | RAM `{specs['ram']}` | SSD `{specs['storage']}`\n"
            report += f"- **소비자 리뷰 평가** (긍정 {ra['positive_ratio']}% / 부정 {ra['negative_ratio']}%)\n"
            report += f"  - **한줄평**: *\"{ra['summary']}\"*\n"
            report += f"  - **장점**:\n"
            for p in ra["pros"]:
                report += f"    - {p}\n"
            report += f"  - **단점**:\n"
            for c in ra["cons"]:
                report += f"    - {c}\n"
            report += "\n"
            
        # 구매 팁 추가
        report += "---\n\n"
        report += "### 💡 에이전트의 구매 가이드 꿀팁\n"
        if len(top_candidates) > 0:
            first = top_candidates[0]
            report += f"1. **{first['name']}** 제품은 사용자의 요구 조건에 가장 부합하는 최종 스코어 **{first['scores']['final_score']}점**으로 1위에 올랐습니다. 특히 가격과 가성비, 평점의 밸런스가 매우 우수합니다.\n"
        report += f"2. 현재 **11번가**와 **네이버쇼핑**의 쿠폰 및 특정 신용카드 즉시할인 적용 여부에 따라 실구매가가 3~5만원 가량 추가 절감될 수 있으니 결제 창에서 혜택을 꼭 확인하세요.\n"
        report += "3. 단점 부분에 기재된 소음/발열 제어나 디스플레이 반사율 등을 꼼꼼히 확인하시고 구매 목적에 최종 부합하는지 신중히 검토해 보시기 바랍니다.\n"
        
        return report

if __name__ == "__main__":
    # 간단 테스트
    from search_agent import SearchAgent
    from price_agent import PriceAgent
    from review_agent import ReviewAgent
    s = SearchAgent()
    p = PriceAgent()
    r = ReviewAgent()
    rec = RecommendAgent()
    
    criteria = {"category": "노트북", "budget": 1000000, "tags": ["가벼움"]}
    s_res = s.run(criteria)
    p_res = p.run(s_res)
    r_res = r.run(p_res, "가벼움")
    final_res = rec.run(r_res, criteria)
    print(final_res["report"])
