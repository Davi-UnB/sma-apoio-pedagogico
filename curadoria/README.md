# Módulo de Curadoria

Este módulo é responsável pela conversão de materiais didáticos em documentos estruturados (JSON do Docling, com Markdown para conferência), a fim de alimentar um RAG (Retrieval-Augmented Generation).

---

## 📁 Estrutura de Diretórios

```text
curadoria/
├── .gitignore
├── README.md
├── requirements.txt
├── materiais/             # ⚠️ Deve ser criada manualmente (ignorada pelo git)
│   └── documento.pdf
├── extracao/
│   ├── extrator_pdf.py    # Script principal de conversão
│   └── saidas/            # Saída gerada (.json, .md e figuras)
├── indexacao/
│   ├── config.py          # modelo de embedding, tamanho do trecho, caminho do banco
│   ├── carregar.py        # 1. lê os JSON do extrator
│   ├── dividir.py         # 2. chunking (HybridChunker do Docling)
│   ├── vetorizar.py       # 3. embeddings
│   ├── armazenar.py       # 4. tudo que fala com o PostgreSQL + pgvector fica só aqui
│   ├── indexar.py         # junta as quatro etapas e faz as conferências
│   └── docker-compose.yml # PostgreSQL 17 com pgvector
├── busca/
│   ├── recuperador.py     # busca densa (cosseno), textual (tsvector) e híbrida (RRF)
│   └── buscar.py          # CLI para testar perguntas no terminal (única ou interativa)
└── api/
    └── servidor.py        # serviço HTTP (FastAPI) consultado pelo AgenteCurador (JADE)
```

> **Atenção:** As pastas `curadoria/materiais/` e `curadoria/extracao/saidas/` estão no `.gitignore` para evitar envio de arquivos pesados ou dados brutos ao repositório.

---

## 🚀 Como Usar

### 1. Pré-requisitos e Instalação

Certifique-se de ter o ambiente virtual em **Python 3.13** ativo (criado na raiz do repositório conforme o [README principal](../README.md)) e instale as dependências (inclui `docling`, `onnxruntime` para OCR, e as bibliotecas de indexação):

```bash
# Na pasta curadoria/
pip install -r requirements.txt
```

### 2. Criar a pasta de materiais e inserir os arquivos

Crie a pasta `materiais` dentro de `curadoria/` (caso ainda não exista) e copie seus arquivos PDF para ela:

```bash
mkdir -p materiais
```

Em seguida, adicione os arquivos `.pdf` que você deseja processar dentro de `curadoria/materiais/`.

### 3. Executar a Extração

Execute o script (os caminhos são relativos ao próprio script, então pode ser chamado de qualquer pasta):

```bash
python extracao/extrator_pdf.py
```

PDFs que já têm `.json` na saída são pulados. Para reprocessar todos:

```bash
python extracao/extrator_pdf.py --forcar
```

Por padrão, o OCR fica desativado (`do_ocr=False`) porque PDFs digitais nativos já possuem camada de texto (mais rápido e fiel, mantendo o recorte de todas as figuras). Para PDFs escaneados, habilite o OCR com `--ocr` (usa `RapidOCR` + `onnxruntime`):

```bash
python extracao/extrator_pdf.py --ocr
```

### 4. Resultados

Os arquivos convertidos serão gerados automaticamente na pasta `curadoria/extracao/saidas/`:
- `<nome>.json`: o `DoclingDocument` completo, **sem perdas**: guarda a página, os títulos e a posição de cada item. É a entrada da indexação (rastreabilidade: "fonte: slide 12").
- `<nome>.md`: o mesmo conteúdo em Markdown, só para conferir a extração com os olhos. O Markdown descarta a página de cada trecho, por isso não é usado na indexação.
- `<nome>_artifacts/`: figuras recortadas em alta resolução, referenciadas pelos dois arquivos com caminhos relativos. Logos, selos e figuras no cabeçalho/rodapé são descartados.

---

## 🔎 Indexação (RAG)

Lê os `.json` da extração, divide em trechos, gera os embeddings e grava no PostgreSQL + pgvector.

### 1. Subir o banco

Com o Docker Desktop aberto:

```bash
docker compose -f indexacao/docker-compose.yml up -d --wait
```

O endereço do banco vem de `DATABASE_URL` (padrão: `postgresql://pibic:pibic@localhost:5432/pibic`).

### 2. Conferir o chunking (sem banco, rápido)

```bash
python indexacao/indexar.py --sem-banco
```

Mostra três conferências: quantos trechos cada arquivo gerou, a distribuição de tamanho (em tokens) e 5 trechos sorteados para ler e comparar com o PDF (página e seção).

### 3. Indexar

```bash
python indexacao/indexar.py
```

Na primeira vez baixa o modelo `BAAI/bge-m3` (~2,3 GB). Cada trecho é gravado com:

| Campo | Exemplo | Para quê |
|---|---|---|
| `id` | `cap_7-p11-t3` | identificador estável (arquivo, página, posição) |
| `texto` | o trecho | o que vai para o LLM |
| `texto_embedding` | títulos da seção + trecho | o que virou vetor |
| `embedding` | vetor de 1024 dimensões | a busca |
| `arquivo` | `cap 7.pdf` | a citação da fonte |
| `paginas` | `{11}` | a citação da fonte |
| `secao` | `Unidade 7 › Gramática` | contexto e filtros |
| `busca_textual` | `tsvector` gerado | busca híbrida (full-text) |

- **Rodar de novo atualiza, não duplica**: o `id` é estável e a gravação é um *upsert*; trechos que deixaram de existir no arquivo são removidos.
- **Cada configuração é uma base separada**: o modelo e os parâmetros de chunking ficam na tabela `bases`, e cada trecho aponta para a base que o gerou. Para um experimento, troque o valor em `config.py` e rode de novo: os vetores de modelos diferentes nunca se misturam.

---

## 🎯 Busca / Recuperação (RAG)

Com o banco no ar e os materiais indexados, teste a recuperação de trechos pelo terminal:

```bash
# Pergunta única (modo denso = baseline por similaridade de cosseno)
python busca/buscar.py "O que é processamento de linguagem natural?"

# Modo interativo (carrega o modelo uma vez só para várias perguntas)
python busca/buscar.py
```

Opções disponíveis para experimentos:

```bash
# Alterar o top-k (padrão: 3) e o modo de recuperação (densa, textual, hibrida)
python busca/buscar.py "Como indicar modo de deslocamento com 去?" -k 5 --modo hibrida

# Filtrar por um PDF específico ou obter saída em JSON
python busca/buscar.py "paradigma neural" --arquivo "Livro_PLN_BPLN_4ed_vol1 cap.pdf" --json
```

---

## 🌐 Serviço HTTP e Integração com o JADE (ADR 0002)

Para conectar a busca ao `AgenteCurador` no JADE, suba o serviço HTTP em um terminal:

```bash
python curadoria/api/servidor.py
```

- Documentação interativa (Swagger): `http://127.0.0.1:8000/docs`
- Healthcheck: `GET http://127.0.0.1:8000/saude`
- Busca: `POST http://127.0.0.1:8000/busca` (devolve JSON por padrão; ou texto formatado quando o cliente envia `Accept: text/plain`, usado pelo `ClienteCuradoria.java`).

Em outro terminal, inicie os agentes JADE:

```bash
cd jade && ./run.sh
```

O `AgenteCurador` lê opcionalmente `CURADORIA_API_URL` (padrão `http://127.0.0.1:8000`), `CURADORIA_TOP_K` (padrão `3`) e `CURADORIA_MODO` (padrão `densa`).



