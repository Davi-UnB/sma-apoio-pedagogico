# 🎓 Sistema Multiagente de Apoio Pedagógico para Ecossistema de Universidade Virtual

Sistema multiagente desenvolvido em **JADE (Java)** integrado a um pipeline **RAG híbrido distribuído em Python**:
- **`AgenteCurador` + `curadoria/` (porta `8000`):** extração de PDFs (Docling), chunking estrutural (`HybridChunker`), embeddings multilíngues (`BAAI/bge-m3`), armazenamento e busca vetorial/textual/híbrida no **PostgreSQL + `pgvector`**.
- **`AgenteEnsino` + `ensino/` (porta `8001`):** engenharia de prompts pedagógicos com ancoragem estrita, citação obrigatória de fontes e geração via LLM (**Google Gemini 4** pela Interactions API ou qualquer provedor compatível com OpenAI via `.env`).
- **`AgenteEstudante`:** interface de interação com o estudante via terminal, comunicando-se por mensagens **FIPA-ACL** (`REQUEST`/`INFORM`/`FAILURE`) com descoberta dinâmica via Páginas Amarelas (**DF**).

---

## 📁 Estrutura do Repositório

```text
.
├── jade/          # Agentes JADE (AgenteEstudante, AgenteEnsino, AgenteCurador) e script run.sh
├── curadoria/     # Extração (Docling), Indexação (pgvector), Busca e API HTTP (:8000) — ver curadoria/README.md
├── ensino/        # Prompts pedagógicos, cliente LLM flexível e API HTTP (:8001) — ver ensino/README.md
└── docs/          # Documentação da arquitetura e registros de decisão
```

---

## 🛠️ Pré-requisitos

- **Python 3.13** *(recomendado: o `onnxruntime` usado pelo `RapidOCR` do Docling ainda não possui wheels pré-compilados para Python 3.15+; no macOS instale com `brew install python@3.13`)*
- **Java 8+** *(o script `jade/run.sh` usa Java 8 se disponível)*
- **Docker Desktop** *(para subir o PostgreSQL 17 + `pgvector`)*

---

## ⚙️ Configuração Inicial (primeira vez)

### 1. Criar e ativar o ambiente virtual Python

```bash
python3.13 -m venv .venv
```

- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```

Atualize o `pip` e instale as dependências:

```bash
pip install --upgrade pip
pip install -r curadoria/requirements.txt
```

### 2. Configurar o `.env` (provedor de LLM)

Crie um arquivo `.env` na raiz do repositório (já ignorado pelo git). Para trocar de provedor ou modelo, basta alterar esse arquivo e reiniciar o servidor de ensino:

```env
# Google Gemini 4 Hydrogen (SDK oficial google-genai / Interactions API)
LLM_MODEL=gemini-4-hydrogen
LLM_API_KEY=sua_chave_do_google_ai_studio
LLM_THINKING_LEVEL=low
```

*(Para respostas mais rápidas em testes diários, use `LLM_MODEL=gemini-3.5-flash-lite`. Para Ollama local, Groq ou OpenAI, veja os exemplos em [ensino/README.md](ensino/README.md).)*

### 3. Preparar o banco e indexar os materiais (uma vez por mudança nos PDFs)

1. Coloque seus PDFs em `curadoria/materiais/`.
2. Suba o PostgreSQL + `pgvector`:
   ```bash
   docker compose -f curadoria/indexacao/docker-compose.yml up -d --wait
   ```
3. Extraia os PDFs (gera `.json`, `.md` e figuras em `curadoria/extracao/saidas/`):
   ```bash
   python curadoria/extracao/extrator_pdf.py
   ```
4. Indexe os trechos e embeddings no banco:
   ```bash
   python curadoria/indexacao/indexar.py
   ```

*(Detalhes e opções avançadas de extração, OCR e busca estão em [curadoria/README.md](curadoria/README.md).)*

---

## 🚀 Como Executar o Sistema Completo

Com o Docker Desktop aberto e o banco `pibic-postgres` em execução:

```bash
docker compose -f curadoria/indexacao/docker-compose.yml up -d --wait
```

Abra **3 terminais** na raiz do repositório:

### Terminal 1 — Serviço de Curadoria (RAG / busca na porta `8000`)
```bash
source .venv/bin/activate
python curadoria/api/servidor.py
```
- Swagger: `http://127.0.0.1:8000/docs` | Healthcheck: `http://127.0.0.1:8000/saude`

### Terminal 2 — Serviço de Ensino (LLM / prompt pedagógico na porta `8001`)
```bash
source .venv/bin/activate
python ensino/servidor.py
```
- Swagger: `http://127.0.0.1:8001/docs` | Healthcheck: `http://127.0.0.1:8001/saude`

### Terminal 3 — Plataforma JADE (agentes + GUI / Sniffer)
```bash
cd jade && ./run.sh
```

Aguarde a mensagem `Digite sua mensagem para o Agente Estudante` e envie sua pergunta (ex.: `O que é PLN?`).

---

## 🧹 Encerrando

- No terminal do JADE, digite `sair` (ou feche a janela RMA).
- Nos terminais Python, pressione `Ctrl+C` e rode `deactivate` para sair do `.venv`.
- Para parar o banco (mantendo os dados salvos no volume Docker):
  ```bash
  docker compose -f curadoria/indexacao/docker-compose.yml down
  ```
