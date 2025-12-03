# ERF Web (Emissor de Relatório Fotográfico)

Versão SaaS (Flask) do gerador de relatórios fotográficos. Envie a planilha, fotos e dados do empreendimento para baixar o PDF.

## Requisitos
- Python 3.10+
- Pip/venv ou Conda

## Instalação
```bash
pip install -r requirements.txt
```

## Uso
```bash
FLASK_APP=app FLASK_DEBUG=1 flask run
# Acesse http://localhost:5000
```
No formulário, selecione:
- Planilha (.xls/.xlsx) com o mesmo layout usado na versão desktop
- Todas as fotos referenciadas na planilha (nomes devem casar)
- Tipo de documento e página inicial
- Nome e endereço do empreendimento

O PDF é baixado após o envio.

## Deploy na Vercel
1. Instale a CLI: `npm i -g vercel`
2. Faça login: `vercel login`
3. No diretório do projeto (`~/programming/erfpedro-web`), rode `vercel` e siga o prompt (link ou novo projeto).
4. Para produção: `vercel --prod`

Notas:
- O arquivo `vercel.json` já aponta `app.py` como função serverless (runtime Python 3.11) e roteia `/assets/*`.
- O filesystem é efêmero; usamos `/tmp` para arquivos enviados, como já está no código.

## Versão web (Flask)

- Instale as dependências: `pip install -r requirements.txt`
- Rode o servidor: `flask --app app run --reload`
- Acesse `http://localhost:5000`, envie a planilha, as fotos e escolha o tipo de documento para baixar o PDF.
  - O pandas usa o `openpyxl` para ler `.xlsx`; já está no requirements, garanta que está instalado.
