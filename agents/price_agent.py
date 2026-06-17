# -*- coding: utf-8 -*-

class PriceAgent:
    def __init__(self):
        pass

    def run(self, search_results: dict) -> dict:
        """
        각 상품 후보에 대해 판매처별 실구매가를 계산합니다.
        search_results 형태: {
            "status": "success",
            "candidates": [...]
        }
        """
        print("[PriceAgent] 가격 비교 및 할인 혜택 적용 시작...")
        
        candidates = search_results.get("candidates", [])
        updated_candidates = []
        
        for item in candidates:
            mall_prices = item.get("mall_prices", {})
            discounts = item.get("discounts", {})
            
            calculated_malls = {}
            best_mall = None
            min_net_price = float('inf')
            best_mall_details = None
            
            for mall, price in mall_prices.items():
                disc = discounts.get(mall, {"coupon": 0, "card": 0, "description": ""})
                coupon_val = disc.get("coupon", 0)
                card_val = disc.get("card", 0)
                desc = disc.get("description", "할인 없음")
                
                # 실구매가 계산 = 기본가 - 쿠폰할인 - 카드할인
                net_price = price - coupon_val - card_val
                # 가격이 음수가 되는 방지
                net_price = max(0, net_price)
                
                calculated_malls[mall] = {
                    "base_price": price,
                    "coupon_discount": coupon_val,
                    "card_discount": card_val,
                    "net_price": net_price,
                    "description": desc
                }
                
                # 최저가 쇼핑몰 갱신
                if net_price < min_net_price:
                    min_net_price = net_price
                    best_mall = mall
                    best_mall_details = {
                        "mall": mall,
                        "base_price": price,
                        "net_price": net_price,
                        "description": desc
                    }
                    
            item_copy = item.copy()
            item_copy["price_analysis"] = {
                "malls": calculated_malls,
                "best_mall": best_mall,
                "min_net_price": min_net_price,
                "best_mall_details": best_mall_details
            }
            updated_candidates.append(item_copy)
            
        print(f"[PriceAgent] 총 {len(updated_candidates)}개 상품의 실구매가 계산 완료.")
        return {
            "status": "success",
            "candidates": updated_candidates
        }

if __name__ == "__main__":
    # 간단 테스트
    from search_agent import SearchAgent
    s_agent = SearchAgent()
    p_agent = PriceAgent()
    s_res = s_agent.run({"category": "노트북", "budget": 1000000, "tags": []})
    p_res = p_agent.run(s_res)
    for c in p_res["candidates"]:
        analysis = c["price_analysis"]
        print(c["name"], "최저몰:", analysis["best_mall"], "최저가:", analysis["min_net_price"])
