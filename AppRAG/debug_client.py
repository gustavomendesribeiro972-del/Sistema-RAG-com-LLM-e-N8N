import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from app.core.embedding_service import EmbeddingService
from app.core.rag_service import RAGService
from app.database.mongodb_client import MongoDBClient
from app.database.redis_client_vectors import RedisClient, RedisVectorStore
from app.database.supabase_client import SupabaseClient
from app.integrations.google_ai_client import GoogleAIClient
from app.integrations.mini_rag_adapter import MiniRAGAdapter
from app.integrations.n8n_client import N8NClient
from app.services.auth_service import AuthService
from app.services.automation_service import AutomationService
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.history_service import HistoryService


def _call_sign_up(auth: AuthService, email: str, password: str, display_name: str) -> object:
    if not display_name.strip():
        raise ValueError("Display name é obrigatório.")

    return auth.sign_up(
        email=email,
        password=password,
        display_name=display_name
    )


def debug_pipeline() -> None:
    print("[1/5] Carregando configurações...")
    settings = get_settings()
    print(f"  Supabase URL: {settings.supabase_url}")
    print(f"  MongoDB DB:   {settings.mongodb_db_name}")
    print(f"  Chat Model:   {settings.chat_model} | Embed Model: {settings.embedding_model}")

    print("\n[2/5] Testando conexões de banco e Google AI...")
    mongo = MongoDBClient(settings.mongodb_uri, settings.mongodb_db_name)
    print("  MongoDB ping:", mongo.test_connection())

    redis_client = RedisClient(settings.redis_uri)
    print("  Redis ping:  ", redis_client.test_connection())
    vector_store = RedisVectorStore(
        redis_client=redis_client,
        vector_dimensions=settings.vector_dimensions,
    )
    print("  Store ping:  ", vector_store.ping())

    ai_client = GoogleAIClient()
    emb_service = EmbeddingService(ai_client=ai_client, expected_dim=settings.vector_dimensions)
    test_vec = emb_service.embed_text("teste de conexao")
    print("  Embedding dim:", len(test_vec))

    print("\n[3/5] Testando autenticação (Supabase Auth)...")
    auth = AuthService()
    mode = input("Digite '1' para LOGIN ou '2' para CADASTRO (Enter p/ pular auth): ").strip()
    if mode in ("1", "2"):
        email = input("Email: ").strip()
        password = input("Senha: ").strip()
        if mode == "1":
            session_info = auth.sign_in(email, password)
        else:
            display_name = input("Seu Nome de Usuário: ").strip()

            if not display_name:
                raise ValueError("O nome completo é obrigatório.")
            
            session_info = _call_sign_up(auth, email, password, display_name)
        print("  Auth resultado:", session_info)

    supabase = SupabaseClient()
    active_user_id: str | None = getattr(auth, "user_id", None)
    if active_user_id and hasattr(supabase, "set_session"):
        supabase.set_session(active_user_id, getattr(auth, "access_token", None))
        print("  Sessão aplicada ao SupabaseClient -> user_id:", active_user_id)

    n8n_client = N8NClient()
    automation = AutomationService(n8n_client)
    mini_rag = MiniRAGAdapter(
        vector_store=vector_store,
        mongo_client=mongo,
        embedding_service=emb_service,
    )
    doc_service = DocumentService(
        supabase_client=supabase,
        mini_rag_adapter=mini_rag,
        automation_service=automation,
    )
    rag_service = RAGService(vector_store=vector_store, embedding_service=emb_service, ai_client=ai_client)
    history_service = HistoryService(supabase_client=supabase)
    chat_service = ChatService(rag_service=rag_service, history_service=history_service)

    print("\n[4/5] Teste opcional de ingestão de arquivo...")
    file_input = input("Caminho de arquivo (.txt/.md/.pdf) p/ ingerir (Enter p/ pular): ").strip().strip('"')
    if file_input:
        doc_user_id = active_user_id or input("user_id obrigatório p/ ingestão: ").strip()
        if not doc_user_id:
            raise ValueError("user_id é obrigatório para ingerir documentos.")
        use_n8n = input("Acionar n8n? (s/N): ").strip().lower() == "s"
        ingest_res = doc_service.ingest_document(file_input, user_id=doc_user_id, use_n8n=use_n8n)
        print("  Ingestão concluída:", {k: v for k, v in ingest_res.items() if k != "raw_text"})

    print("\n[5/5] Teste de Chat RAG e Histórico...")
    question = input("Digite uma pergunta para o RAG (Enter p/ pular): ").strip()
    if question:
        chat_res = chat_service.ask(question)
        print("  Resposta:", chat_res["answer"])
        print("  Qtd fontes:", len(chat_res.get("sources", [])))

    hist = history_service.get_history(limit=5)
    print(f"  Histórico retornado ({len(hist)} itens):", hist[:2])

    mongo.close()
    print("\nDebug finalizado.")


if __name__ == "__main__":
    debug_pipeline()