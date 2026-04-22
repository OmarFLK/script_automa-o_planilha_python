from argparse import ArgumentParser
from pathlib import Path

from utils import (
    aguardar_login_linkedin,
    buscar_google,
    carregar_planilha,
    configurar_driver,
    extrair_dados,
    limpar_texto,
    salvar_resultado,
)

#Credenciais>

# codpy r.o.: 
#python3 "automação/main.py"


BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_ENTRADA = BASE_DIR / "MAILCHIMP -CB.xlsx"
ARQUIVO_SAIDA = BASE_DIR / "resultado.xlsx"
LIMITE_REGISTROS = 600
SALVAR_A_CADA = 10


def parse_args():
    parser = ArgumentParser(
        description="Enriquece leads de uma planilha Excel buscando cargo e descricao no LinkedIn."
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Executa o Chrome em modo headless.",
    )
    parser.add_argument(
        "--sem-login",
        action="store_true",
        help="Nao aguarda login manual no LinkedIn antes de iniciar.",
    )
    parser.add_argument(
        "--limite",
        type=int,
        default=LIMITE_REGISTROS,
        help=f"Quantidade maxima de registros a processar. Padrao: {LIMITE_REGISTROS}.",
    )
    return parser.parse_args()


def preparar_dataframe():
    arquivo_base = ARQUIVO_SAIDA if ARQUIVO_SAIDA.exists() else ARQUIVO_ENTRADA
    df, colunas = carregar_planilha(arquivo_base)

    if "cargo" not in df.columns:
        df["cargo"] = ""
    if "descricao" not in df.columns:
        df["descricao"] = ""

    return df, colunas


def processar_registros(df, colunas, driver, limite: int) -> None:
    total = min(len(df), limite)

    for indice in range(total):
        nome = limpar_texto(df.at[indice, colunas["nome"]]) if colunas["nome"] else ""
        email = limpar_texto(df.at[indice, colunas["email"]]) if colunas["email"] else ""
        empresa = limpar_texto(df.at[indice, colunas["empresa"]]) if colunas["empresa"] else ""

        if not nome and not email:
            print(f"[{indice + 1}/{total}] Linha vazia. Pulando.")
            continue

        cargo_atual = limpar_texto(df.at[indice, "cargo"])
        descricao_atual = limpar_texto(df.at[indice, "descricao"])
        if cargo_atual and descricao_atual and cargo_atual != "nao achei" and descricao_atual != "nao achei":
            print(f"[{indice + 1}/{total}] Registro ja preenchido para {nome or email}. Pulando.")
            continue

        print(f"[{indice + 1}/{total}] Processando: {nome or email} - {empresa or 'sem empresa'}")

        try:
            resultado_google = buscar_google(driver, nome or email, empresa)
            if not resultado_google:
                df.at[indice, "cargo"] = "nao achei"
                df.at[indice, "descricao"] = "nao achei"
            else:
                cargo, descricao = extrair_dados(
                    driver,
                    resultado_google.get("url", ""),
                    resultado_google.get("titulo", ""),
                    resultado_google.get("descricao", ""),
                )
                df.at[indice, "cargo"] = cargo
                df.at[indice, "descricao"] = descricao
        except Exception as erro:
            print(f"Erro ao processar '{nome or email}': {erro}")
            if not limpar_texto(df.at[indice, "cargo"]):
                df.at[indice, "cargo"] = "nao achei"
            if not limpar_texto(df.at[indice, "descricao"]):
                df.at[indice, "descricao"] = "nao achei"

        if (indice + 1) % SALVAR_A_CADA == 0:
            salvar_resultado(df, ARQUIVO_SAIDA)
            print(f"Progresso salvo em: {ARQUIVO_SAIDA}")


def main():
    args = parse_args()

    if not ARQUIVO_ENTRADA.exists() and not ARQUIVO_SAIDA.exists():
        raise FileNotFoundError(
            f"Arquivo de entrada nao encontrado em: {ARQUIVO_ENTRADA}"
        )

    df, colunas = preparar_dataframe()
    driver = configurar_driver(headless=args.headless)

    try:
        if not args.sem_login and not args.headless:
            aguardar_login_linkedin(driver)

        processar_registros(df, colunas, driver, args.limite)
    finally:
        salvar_resultado(df, ARQUIVO_SAIDA)
        print(f"Arquivo final salvo em: {ARQUIVO_SAIDA}")
        driver.quit()


if __name__ == "__main__":
    main()
