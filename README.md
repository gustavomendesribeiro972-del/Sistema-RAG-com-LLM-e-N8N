# Sistema-RAG-com-LLM-e-N8N
Sistema RAG com LLM e N8N para um Trabalho complementar de P.B.D.D. (UNIFSA 28M4A)

Identificação:
Guilherme Mendes Ribeiro

Materia:
Projeto de Banco de Dados
professor: Anderson Soares Costa

Utilizo:

Python = Linguagem principal;
PyQt6 = Interface grafica;
Redis = Banco de dados vetorial em RAM;
MongoDB = Metadados e histórico;
Supabase = Armazenamento dos documentos;
miniRAG = geração RAG;
Gemini API = I.A. generativa;
N8N = Automação de 'workflows';

Processamento:

PYQT Envia a solicitação;
N8N recebe a solicitação;
Supabase armazena o documento original;
MiniRAG extrai o texto e divide em chunks, gerando os 'embeddings';
Redis + MongoDB Armazena os vetores e metadados;
N8N atualiza o status e notifica a aplicação;

Quando um documento é cadastrado, o N8N identifica o que terminou, solicita um resumo ao gemini, registra o resumo no MongoDB e disponibiliza o resumo via PyQt6;

Também, o N8N pode registrar:
	-Documentos Processados;
	-Falhas de processamento;
	-Horário de execução;
	-Quantidade de documentos cadastrados;
	-Notificações de conclusão.

Arquitetura dos "embeddings":
Documento PDF / DOCX / TXT
->Extração e divisão em chunks;
->Setence Transformers(all_MiniLM_L6-v2);
->Redis Vector Database que armazena os embeddings.
