from google import genai

client = genai.Client(api_key="AQ.Ab8RN6LyDHDIQzZCFtWTTMDhah-B2DGuJ_pttgSCH8D6u67oQg")

resposta = client.models.generate_content(
    model="gemini-4-hydrogen",
    contents="Explique RAG em duas frases."
)
print("Chat: ", resposta.text)

emb = client.models.embed_content(
    model="gemini-embedding-2",
    contents="Exemplo de texto para gerar vetor de embedding"
)
print(emb.embeddings)