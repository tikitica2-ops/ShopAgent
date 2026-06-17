# -*- coding: utf-8 -*-
from mock_data import PRODUCTS

class SearchAgent:
    def __init__(self):
        self.products = PRODUCTS

    def run(self, criteria: dict) -> dict:
        """
        검색 기준에 부합하는 상품 후보 리스트를 필터링하고 반환합니다.
        criteria 형태: {
            "category": "노트북",
            "budget": 1000000,          # 예산 (원) - None일 수 있음
            "tags": ["사무용", "가벼움"]  # 용도 및 선호 태그
        }
        """
        print(f"[SearchAgent] 검색 시작... 기준: {criteria}")
        
        category = criteria.get("category", "노트북")
        budget = criteria.get("budget")
        budget_op = criteria.get("budget_operator", "<=")
        tags = criteria.get("tags", [])
        
        candidates = []
        
        for p in self.products:
            # 1. 카테고리 매칭
            if p["category"] != category:
                continue
                
            # 2. 가격 검증
            min_price = min(p["mall_prices"].values())
            if budget is not None:
                if budget_op == "<=" and min_price > budget:
                    continue
                elif budget_op == ">=" and min_price < budget:
                    continue
                
            # 3. 가중치/태그 일치도 평가
            matching_tags = [t for t in tags if t in p["tags"]]
            match_score = len(matching_tags)
            
            candidates.append({
                "product": p,
                "min_base_price": min_price,
                "match_score": match_score,
                "matching_tags": matching_tags
            })
            
        # 만약 조건에 부합하는 상품이 아예 없다면 (예: 150만원 이상을 찾는데 최고가가 125만원인 경우)
        fallback_match = False
        if not candidates and budget is not None and budget_op == ">=":
            print("[SearchAgent] 예산 이상 조건에 맞는 고가 제품이 없습니다. 매장 내 최고가 제품들로 대안을 구성합니다.")
            fallback_match = True
            
            all_options = []
            for p in self.products:
                if p["category"] != category:
                    continue
                min_price = min(p["mall_prices"].values())
                matching_tags = [t for t in tags if t in p["tags"]]
                match_score = len(matching_tags)
                all_options.append({
                    "product": p,
                    "min_base_price": min_price,
                    "match_score": match_score,
                    "matching_tags": matching_tags
                })
            # 가격 내림차순 정렬 (가장 고가 제품군이 최상단으로 오도록)
            all_options.sort(key=lambda x: x["min_base_price"], reverse=True)
            candidates = all_options[:3]
            
        # 정렬 처리
        if not fallback_match:
            # 기본 정렬: 태그 매칭이 많이 된 순 -> 가격이 낮은 순
            candidates.sort(key=lambda x: (-x["match_score"], x["min_base_price"]))
        else:
            # Fallback 정렬: 가격이 비싼 프리미엄 기종 순으로 유지
            candidates.sort(key=lambda x: x["min_base_price"], reverse=True)
        
        # 반환할 최종 리스트 (원본 상품 정보 복제하여 가공)
        result_list = []
        for c in candidates:
            p = c["product"]
            result_list.append({
                "id": p["id"],
                "name": p["name"],
                "category": p["category"],
                "specs": p["specs"],
                "tags": p["tags"],
                "rating": p["rating"],
                "mall_prices": p["mall_prices"],
                "discounts": p["discounts"],
                "match_score": c["match_score"],
                "matching_tags": c["matching_tags"]
            })
            
        print(f"[SearchAgent] 후보군 {len(result_list)}종 검출 완료. (Fallback: {fallback_match})")
        return {
            "status": "success",
            "candidates": result_list,
            "fallback_match": fallback_match
        }

if __name__ == "__main__":
    # 간단 테스트
    agent = SearchAgent()
    res = agent.run({"category": "노트북", "budget": 1000000, "tags": ["가벼움"]})
    for c in res["candidates"]:
        print(c["name"], c["mall_prices"], "태그 매칭:", c["matching_tags"])
