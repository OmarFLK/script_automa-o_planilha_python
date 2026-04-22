# Script de automacao para enriquecimento de planilhas

Este projeto automatiza a busca de informacoes publicas para enriquecer uma base de leads em Excel. O fluxo le nome, email e empresa de uma planilha, pesquisa o perfil da pessoa no LinkedIn via Google e tenta preencher duas colunas novas:

- `cargo`
- `descricao`

O foco do repositorio e subir apenas o codigo Python base. Arquivos de planilha, resultados e outros dados locais ficam bloqueados no `.gitignore`.

## O que o script faz

O script:

1. Le uma planilha Excel mesmo quando o cabecalho nao esta exatamente na primeira linha.
2. Tenta identificar automaticamente as colunas de nome, email e empresa.
3. Abre o navegador com Selenium.
4. Faz login manual no LinkedIn, quando necessario.
5. Pesquisa cada contato no Google para encontrar o perfil do LinkedIn.
6. Extrai um cargo resumido e uma breve descricao publica do perfil.
7. Salva o progresso periodicamente em um arquivo de resultado.

## Estrutura

- `main.py`: ponto de entrada da automacao
- `utils.py`: funcoes auxiliares de leitura de planilha, busca e extracao
- `requirements.txt`: dependencias do projeto

## Requisitos

- Python 3.10+
- Google Chrome instalado
- ChromeDriver compativel com a versao do seu Chrome

## Instalacao

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Como executar

Por padrao, o script procura estes arquivos na mesma pasta:

- entrada: `MAILCHIMP -CB.xlsx`
- saida: `resultado.xlsx`

Execucao normal:

```bash
python3 main.py
```

Modo headless:

```bash
python3 main.py --headless
```

Pular espera de login manual:

```bash
python3 main.py --sem-login
```

Limitar a quantidade de registros:

```bash
python3 main.py --limite 100
```

## Formato esperado da planilha

O script tenta localizar automaticamente colunas relacionadas a:

- nome do contato
- email
- empresa

Ele aceita variacoes de cabecalho como `nome`, `responsavel`, `contato`, `email`, `e-mail`, `empresa`, `cliente` e similares.

Durante o processamento, o script adiciona ou reaproveita:

- `cargo`
- `descricao`

## Como o processamento funciona

- Se `resultado.xlsx` ja existir, o script continua a partir dele.
- Se um registro ja tiver `cargo` e `descricao`, ele e pulado.
- A cada 10 registros, o progresso e salvo.
- No final, o arquivo de saida e salvo novamente.

Quando nao encontra informacoes, o script preenche:

```text
nao achei
```

## Observacoes importantes

- O login no LinkedIn e manual por padrao.
- A extracao depende da estrutura publica das paginas do Google e do LinkedIn, entao pode exigir manutencao no futuro.
- O projeto foi pensado para uso interno e apoio operacional, nao como integracao oficial com APIs dessas plataformas.

## Privacidade e seguranca

Este repositorio foi configurado para nao subir planilhas nem resultados locais. O `.gitignore` bloqueia formatos de planilha e arquivos gerados, incluindo:

- `*.xlsx`
- `*.xls`
- `*.csv`
- `resultado*`

Assim, ficam versionados apenas os arquivos de codigo e documentacao.
