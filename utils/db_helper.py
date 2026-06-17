# -*- coding: utf-8 -*-
import os
import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

# .env 로드
load_dotenv()

class DBHelper:
    def __init__(self):
        # OpenAI API Key가 있는지 확인
        api_key = os.getenv("OPENAI_API_KEY")
        
        # API Key가 있으면 OpenAI Embedding 사용, 없으면 기본 SentenceTransformer(로컬) 사용
        if api_key:
            self.embedding_fn = embedding_functions.OpenAIEmbeddingFunction(
                api_key=api_key,
                model_name="text-embedding-3-small"
            )
            print("[DBHelper] OpenAI Embedding Function을 사용합니다.")
        else:
            # 기본 임베딩 (Default: all-MiniLM-L6-v2)
            self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
            print("[DBHelper] API Key가 없어 기본 Embedding Function을 사용합니다. (로컬 CPU 연산)")
            
        # 인메모리 ChromaDB 클라이언트 설정 (데모 실행 시마다 초기화되도록)
        self.client = chromadb.EphemeralClient()
        self.collection = self.client.get_or_create_collection(
            name="product_reviews",
            embedding_function=self.embedding_fn
        )

    def initialize_db(self, products):
        """
        모의 데이터의 리뷰들을 ChromaDB에 적재합니다.
        """
        print("[DBHelper] DB 초기화 및 리뷰 적재 시작...")
        documents = []
        metadatas = []
        ids = []
        
        for p in products:
            pid = p["id"]
            reviews = p.get("reviews", [])
            for idx, r_text in enumerate(reviews):
                documents.append(r_text)
                metadatas.append({"product_id": pid})
                ids.append(f"{pid}_rev_{idx}")
                
        if documents:
            self.collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            print(f"[DBHelper] 총 {len(documents)}개의 리뷰가 로드되었습니다.")
        else:
            print("[DBHelper] 로드할 리뷰가 없습니다.")

    def search_reviews(self, product_id: str, query: str, k: int = 5):
        """
        특정 상품에 대해 쿼리와 유사한 리뷰 k개를 검색합니다.
        """
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=k,
                where={"product_id": product_id}
            )
            # 결과 가공
            if results and 'documents' in results and results['documents']:
                return results['documents'][0]
            return []
        except Exception as e:
            print(f"[DBHelper] 검색 오류: {e}")
            return []

    def get_all_reviews(self, product_id: str):
        """
        특정 상품의 모든 리뷰를 가져옵니다.
        """
        try:
            results = self.collection.get(
                where={"product_id": product_id}
            )
            return results.get('documents', [])
        except Exception as e:
            print(f"[DBHelper] 조회 오류: {e}")
            return []

# 싱글톤 인스턴스 제공
db_helper_instance = None

def get_db_helper(products=None):
    global db_helper_instance
    if db_helper_instance is None:
        db_helper_instance = DBHelper()
        if products:
            db_helper_instance.initialize_db(products)
    return db_helper_instance
