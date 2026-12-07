"""Experimentos comparativos para os algoritmos de Maximum Cut.

Gera grafos ponderados reproduziveis, executa os algoritmos exato e
alternativo sobre as mesmas instancias, aplica limite de tempo ao exato e
salva resultados em CSV e graficos SVG.

Uso:
    python experimentos.py
    python experimentos.py --sizes 8,10,12,14,16,18,20,22 --instances 3
    python experimentos.py --densities 0.25,0.50,0.75 --time-limit 5

Os algoritmos implementados sao deterministas. As diferentes sementes geram
instancias diferentes; nao sao repeticoes aleatorias do algoritmo sobre a
mesma instancia.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import multiprocessing as mp
import random
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from maximum_cut_alternativo import maximum_cut_alternativo
from maximum_cut_exato import maximum_cut_exato


CAMPOS_DETALHADOS = [
    "n",
    "m",
    "densidade_solicitada",
    "densidade_real",
    "semente",
    "peso_total",
    "limite_tempo_exato_s",
    "status_exato",
    "tempo_exato_s",
    "tempo_ate_timeout_s",
    "valor_otimo",
    "erro_exato",
    "tempo_alternativo_s",
    "valor_guloso",
    "valor_alternativo",
    "qualidade_alternativo_pct",
    "passagens_busca_local",
    "convergiu_busca_local",
]

CAMPOS_RESUMO = [
    "n",
    "densidade_solicitada",
    "instancias",
    "exatos_concluidos",
    "timeouts_exato",
    "tempo_medio_exato_s_concluidos",
    "tempo_medio_alternativo_s",
    "valor_otimo_medio_concluidos",
    "valor_alternativo_medio_todas_instancias",
    "valor_alternativo_medio_pares_com_otimo",
    "qualidade_media_pct",
]


def parse_lista_int(texto: str) -> list[int]:
    try:
        valores = [int(parte.strip()) for parte in texto.split(",") if parte.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Informe inteiros separados por virgula.") from exc
    if not valores or any(valor <= 0 for valor in valores):
        raise argparse.ArgumentTypeError("Os tamanhos devem ser inteiros positivos.")
    if len(set(valores)) != len(valores):
        raise argparse.ArgumentTypeError("Os tamanhos nao devem se repetir.")
    return valores


def parse_lista_float(texto: str) -> list[float]:
    try:
        valores = [float(parte.strip()) for parte in texto.split(",") if parte.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Informe densidades separadas por virgula.") from exc
    if not valores or any(not 0 < valor <= 1 for valor in valores):
        raise argparse.ArgumentTypeError("Cada densidade deve estar no intervalo (0, 1].")
    if len(set(valores)) != len(valores):
        raise argparse.ArgumentTypeError("As densidades nao devem se repetir.")
    return valores


def gerar_grafo_aleatorio(
    n: int,
    densidade: float,
    peso_min: int,
    peso_max: int,
    semente: int,
) -> list[tuple[int, int, int]]:
    """Gera um grafo simples nao direcionado com pesos inteiros positivos."""
    rng = random.Random(semente)
    arestas: list[tuple[int, int, int]] = []

    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < densidade:
                peso = rng.randint(peso_min, peso_max)
                arestas.append((u, v, peso))

    return arestas


def _worker_exato(pipe_envio: Any, n: int, arestas: list[tuple[int, int, int]]) -> None:
    """Executa o exato em processo isolado para permitir encerramento por timeout."""
    try:
        inicio = time.perf_counter()
        resultado = maximum_cut_exato(n, arestas)
        duracao = time.perf_counter() - inicio
        pipe_envio.send(
            {
                "status": "concluido",
                "tempo_s": duracao,
                "valor_otimo": resultado["valor"],
            }
        )
    except BaseException as exc:  # envia a falha ao processo principal
        pipe_envio.send({"status": "erro", "erro": f"{type(exc).__name__}: {exc}"})
    finally:
        pipe_envio.close()


def executar_exato_com_limite(
    n: int,
    arestas: list[tuple[int, int, int]],
    limite_s: float,
) -> dict[str, Any]:
    """Executa o algoritmo exato em processo separado e aplica timeout real."""
    metodos = mp.get_all_start_methods()
    contexto = mp.get_context("fork" if "fork" in metodos else "spawn")
    recebimento, envio = contexto.Pipe(duplex=False)
    processo = contexto.Process(target=_worker_exato, args=(envio, n, arestas))

    inicio_parede = time.perf_counter()
    processo.start()
    envio.close()
    processo.join(limite_s)
    tempo_parede = time.perf_counter() - inicio_parede

    if processo.is_alive():
        processo.terminate()
        processo.join()
        recebimento.close()
        return {
            "status": "timeout",
            "tempo_s": None,
            "tempo_ate_timeout_s": tempo_parede,
            "valor_otimo": None,
            "erro": None,
        }

    if recebimento.poll(1.0):
        dados = recebimento.recv()
    else:
        dados = {"status": "erro", "erro": "O processo terminou sem retornar resultado."}

    recebimento.close()

    if dados.get("status") == "concluido":
        return {
            "status": "concluido",
            "tempo_s": dados["tempo_s"],
            "tempo_ate_timeout_s": None,
            "valor_otimo": dados["valor_otimo"],
            "erro": None,
        }

    return {
        "status": "erro",
        "tempo_s": None,
        "tempo_ate_timeout_s": tempo_parede,
        "valor_otimo": None,
        "erro": dados.get("erro", "Erro desconhecido no processo exato."),
    }


def executar_alternativo(
    n: int,
    arestas: list[tuple[int, int, int]],
    max_passes: int | None,
) -> tuple[dict[str, Any], float]:
    inicio = time.perf_counter()
    resultado = maximum_cut_alternativo(n, arestas, max_passes=max_passes)
    duracao = time.perf_counter() - inicio
    return resultado, duracao


def escrever_csv(caminho: Path, campos: list[str], linhas: list[dict[str, Any]]) -> None:
    with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


def media_ou_vazio(valores: list[float | int]) -> float | str:
    return statistics.mean(valores) if valores else ""


def resumir_resultados(linhas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grupos: dict[tuple[int, float], list[dict[str, Any]]] = defaultdict(list)
    for linha in linhas:
        grupos[(linha["n"], linha["densidade_solicitada"])].append(linha)

    resumo: list[dict[str, Any]] = []
    for (n, densidade), grupo in sorted(grupos.items()):
        concluidos = [r for r in grupo if r["status_exato"] == "concluido"]
        timeouts = [r for r in grupo if r["status_exato"] == "timeout"]
        tempos_exatos = [r["tempo_exato_s"] for r in concluidos]
        tempos_alternativos = [r["tempo_alternativo_s"] for r in grupo]
        valores_otimos = [r["valor_otimo"] for r in concluidos]
        valores_alt_todos = [r["valor_alternativo"] for r in grupo]
        valores_alt_pares = [r["valor_alternativo"] for r in concluidos]
        qualidades = [r["qualidade_alternativo_pct"] for r in concluidos
                      if r["qualidade_alternativo_pct"] != ""]

        resumo.append(
            {
                "n": n,
                "densidade_solicitada": densidade,
                "instancias": len(grupo),
                "exatos_concluidos": len(concluidos),
                "timeouts_exato": len(timeouts),
                "tempo_medio_exato_s_concluidos": media_ou_vazio(tempos_exatos),
                "tempo_medio_alternativo_s": media_ou_vazio(tempos_alternativos),
                "valor_otimo_medio_concluidos": media_ou_vazio(valores_otimos),
                "valor_alternativo_medio_todas_instancias": media_ou_vazio(valores_alt_todos),
                "valor_alternativo_medio_pares_com_otimo": media_ou_vazio(valores_alt_pares),
                "qualidade_media_pct": media_ou_vazio(qualidades),
            }
        )

    return resumo


def formatar_numero(valor: Any, casas: int = 4) -> str:
    if valor == "" or valor is None:
        return "—"
    if isinstance(valor, float):
        return f"{valor:.{casas}f}"
    return str(valor)


def imprimir_resumo(resumo: list[dict[str, Any]], limite_s: float) -> None:
    print("\nRESUMO DOS EXPERIMENTOS")
    print(f"Limite de tempo do algoritmo exato: {limite_s:.2f} s por instancia")
    cabecalho = (
        f"{'n':>4} {'dens.':>7} {'inst.':>6} {'exatos':>7} {'timeouts':>9} "
        f"{'t.exato medio(s)':>18} {'t.alt medio(s)':>16} {'qualidade(%)':>14}"
    )
    print(cabecalho)
    print("-" * len(cabecalho))
    for r in resumo:
        print(
            f"{r['n']:>4} {r['densidade_solicitada']:>7.2f} {r['instancias']:>6} "
            f"{r['exatos_concluidos']:>7} {r['timeouts_exato']:>9} "
            f"{formatar_numero(r['tempo_medio_exato_s_concluidos']):>18} "
            f"{formatar_numero(r['tempo_medio_alternativo_s']):>16} "
            f"{formatar_numero(r['qualidade_media_pct'], 2):>14}"
        )


def escrever_svg_linhas(
    caminho: Path,
    titulo: str,
    subtitulo: str,
    series: list[dict[str, Any]],
    x_valores: list[int],
    y_min: float,
    y_max: float,
    log_y: bool = False,
    referencia_y: float | None = None,
    unidade_y: str = "",
) -> None:
    """Cria grafico SVG sem dependencias externas."""
    largura, altura = 1100, 620
    esquerda, topo, largura_plot, altura_plot = 95, 105, 700, 405
    direita = esquerda + largura_plot
    base = topo + altura_plot

    def y_transformar(valor: float) -> float:
        if log_y:
            valor = max(valor, y_min)
            minimo = math.log10(y_min)
            maximo = math.log10(y_max)
            proporcao = (math.log10(valor) - minimo) / (maximo - minimo)
        else:
            proporcao = (valor - y_min) / (y_max - y_min)
        return base - proporcao * altura_plot

    def x_transformar(valor: int) -> float:
        if len(x_valores) == 1:
            return esquerda + largura_plot / 2
        indice = x_valores.index(valor)
        return esquerda + indice * largura_plot / (len(x_valores) - 1)

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{esquerda}" y="42" font-family="Arial" font-size="25" font-weight="bold">{html.escape(titulo)}</text>',
        f'<text x="{esquerda}" y="70" font-family="Arial" font-size="14" fill="#555">{html.escape(subtitulo)}</text>',
    ]

    if log_y:
        exp_min = math.floor(math.log10(y_min))
        exp_max = math.ceil(math.log10(y_max))
        ticks = [10.0 ** e for e in range(exp_min, exp_max + 1)]
        ticks = [t for t in ticks if y_min <= t <= y_max]
    else:
        ticks = [y_min + (y_max - y_min) * i / 4 for i in range(5)]

    for tick in ticks:
        y = y_transformar(tick)
        partes.append(f'<line x1="{esquerda}" y1="{y:.1f}" x2="{direita}" y2="{y:.1f}" stroke="#dddddd" stroke-width="1"/>')
        rotulo = f"{tick:g}{unidade_y}"
        partes.append(f'<text x="{esquerda - 12}" y="{y + 5:.1f}" text-anchor="end" font-family="Arial" font-size="13" fill="#333">{rotulo}</text>')

    for x in x_valores:
        px = x_transformar(x)
        partes.append(f'<line x1="{px:.1f}" y1="{topo}" x2="{px:.1f}" y2="{base}" stroke="#eeeeee" stroke-width="1"/>')
        partes.append(f'<text x="{px:.1f}" y="{base + 25}" text-anchor="middle" font-family="Arial" font-size="14" fill="#333">{x}</text>')

    if referencia_y is not None and y_min <= referencia_y <= y_max:
        yref = y_transformar(referencia_y)
        partes.append(f'<line x1="{esquerda}" y1="{yref:.1f}" x2="{direita}" y2="{yref:.1f}" stroke="#333333" stroke-width="2" stroke-dasharray="8,6"/>')
        partes.append(f'<text x="{direita - 5}" y="{yref - 8:.1f}" text-anchor="end" font-family="Arial" font-size="12" fill="#333">Referencia: {referencia_y:g}{unidade_y}</text>')

    partes.append(f'<line x1="{esquerda}" y1="{topo}" x2="{esquerda}" y2="{base}" stroke="#222" stroke-width="2"/>')
    partes.append(f'<line x1="{esquerda}" y1="{base}" x2="{direita}" y2="{base}" stroke="#222" stroke-width="2"/>')
    partes.append(f'<text x="{esquerda + largura_plot / 2}" y="{base + 58}" text-anchor="middle" font-family="Arial" font-size="16">Numero de vertices (n)</text>')
    partes.append(f'<text x="25" y="{topo + altura_plot / 2}" text-anchor="middle" transform="rotate(-90 25 {topo + altura_plot / 2})" font-family="Arial" font-size="16">{html.escape(unidade_y or "Valor")}</text>')

    legenda_y = topo + 10
    for serie in series:
        pontos = [(x, y) for x, y in serie["dados"] if y is not None and y > 0 if log_y] if log_y else serie["dados"]
        pontos = [(x, y) for x, y in pontos if y is not None and y_min <= y <= y_max]
        if pontos:
            coordenadas = " ".join(f"{x_transformar(x):.1f},{y_transformar(y):.1f}" for x, y in pontos)
            dash = ' stroke-dasharray="7,5"' if serie.get("tracejado") else ""
            partes.append(f'<polyline points="{coordenadas}" fill="none" stroke="{serie["cor"]}" stroke-width="3"{dash}/>' )
            for x, y in pontos:
                partes.append(f'<circle cx="{x_transformar(x):.1f}" cy="{y_transformar(y):.1f}" r="5" fill="{serie["cor"]}"/>')
        partes.append(f'<line x1="845" y1="{legenda_y}" x2="885" y2="{legenda_y}" stroke="{serie["cor"]}" stroke-width="3"' + (' stroke-dasharray="7,5"' if serie.get("tracejado") else '') + '/>')
        partes.append(f'<text x="895" y="{legenda_y + 5}" font-family="Arial" font-size="13" fill="#222">{html.escape(serie["nome"])}</text>')
        legenda_y += 28

    partes.append('</svg>')
    caminho.write_text("\n".join(partes), encoding="utf-8")


def gerar_graficos(resumo: list[dict[str, Any]], diretorio: Path) -> None:
    densidades = sorted({r["densidade_solicitada"] for r in resumo})
    tamanhos = sorted({r["n"] for r in resumo})
    paleta = ["#2563eb", "#dc2626", "#059669", "#9333ea", "#d97706"]

    series_tempo: list[dict[str, Any]] = []
    series_qualidade: list[dict[str, Any]] = []

    maior_tempo = 0.0
    menor_tempo = float("inf")
    for indice, densidade in enumerate(densidades):
        grupo = [r for r in resumo if r["densidade_solicitada"] == densidade]
        cor = paleta[indice % len(paleta)]

        dados_exato = []
        dados_alt = []
        dados_qualidade = []
        for r in grupo:
            te = r["tempo_medio_exato_s_concluidos"]
            ta = r["tempo_medio_alternativo_s"]
            q = r["qualidade_media_pct"]
            dados_exato.append((r["n"], te if te != "" else None))
            dados_alt.append((r["n"], ta if ta != "" else None))
            dados_qualidade.append((r["n"], q if q != "" else None))
            for valor in (te, ta):
                if valor != "" and valor is not None and valor > 0:
                    maior_tempo = max(maior_tempo, valor)
                    menor_tempo = min(menor_tempo, valor)

        series_tempo.append({"nome": f"Exato (d={densidade:.2f})", "cor": cor, "dados": dados_exato})
        series_tempo.append({"nome": f"Alternativo (d={densidade:.2f})", "cor": cor, "dados": dados_alt, "tracejado": True})
        series_qualidade.append({"nome": f"Densidade {densidade:.2f}", "cor": cor, "dados": dados_qualidade})

    if not math.isfinite(menor_tempo) or maior_tempo <= 0:
        menor_tempo, maior_tempo = 0.0001, 1.0
    y_min = 10 ** math.floor(math.log10(menor_tempo))
    y_max = 10 ** math.ceil(math.log10(maior_tempo * 1.2))
    if y_min == y_max:
        y_max = y_min * 10

    escrever_svg_linhas(
        diretorio / "tempo_medio.svg",
        "Tempo medio de execucao",
        "Media das instancias em que o algoritmo exato concluiu; escala logaritmica. Timeouts estao contabilizados no CSV.",
        series_tempo,
        tamanhos,
        y_min,
        y_max,
        log_y=True,
        unidade_y="Tempo (s)",
    )

    escrever_svg_linhas(
        diretorio / "qualidade_alternativo.svg",
        "Qualidade media da solucao alternativa",
        "Media calculada somente nas instancias em que o valor otimo foi obtido pelo algoritmo exato.",
        series_qualidade,
        tamanhos,
        0,
        100,
        log_y=False,
        referencia_y=50,
        unidade_y="Qualidade (%)",
    )


def executar_experimentos(args: argparse.Namespace) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    diretorio = Path(args.output_dir)
    diretorio.mkdir(parents=True, exist_ok=True)

    linhas: list[dict[str, Any]] = []
    total = len(args.sizes) * len(args.densities) * args.instances
    contador = 0

    for densidade_indice, densidade in enumerate(args.densities):
        for n in args.sizes:
            for indice_instancia in range(args.instances):
                contador += 1
                semente = args.seed + n * 10000 + densidade_indice * 1000 + indice_instancia
                arestas = gerar_grafo_aleatorio(
                    n,
                    densidade,
                    args.weight_min,
                    args.weight_max,
                    semente,
                )
                m = len(arestas)
                total_possivel = n * (n - 1) // 2
                densidade_real = (m / total_possivel) if total_possivel else 0.0
                peso_total = sum(peso for _, _, peso in arestas)
                max_passes = args.max_passes if args.max_passes is not None else n

                print(
                    f"[{contador}/{total}] n={n}, densidade={densidade:.2f}, "
                    f"instancia={indice_instancia + 1}/{args.instances}, m={m} ...",
                    flush=True,
                )

                exato = executar_exato_com_limite(n, arestas, args.time_limit)
                alternativo, tempo_alternativo = executar_alternativo(
                    n, arestas, max_passes
                )

                qualidade: float | str = ""
                if exato["status"] == "concluido":
                    # A solucao alternativa nunca pode superar o otimo; a
                    # garantia 1/2 deve valer para pesos nao negativos.
                    if alternativo["valor"] > exato["valor_otimo"]:
                        raise AssertionError("A solucao alternativa superou o valor otimo calculado.")
                    if 2 * alternativo["valor"] < exato["valor_otimo"]:
                        raise AssertionError("A garantia de aproximacao 1/2 foi violada.")
                    if exato["valor_otimo"] > 0:
                        qualidade = 100.0 * alternativo["valor"] / exato["valor_otimo"]

                linhas.append(
                    {
                        "n": n,
                        "m": m,
                        "densidade_solicitada": densidade,
                        "densidade_real": densidade_real,
                        "semente": semente,
                        "peso_total": peso_total,
                        "limite_tempo_exato_s": args.time_limit,
                        "status_exato": exato["status"],
                        "tempo_exato_s": exato["tempo_s"] if exato["tempo_s"] is not None else "",
                        "tempo_ate_timeout_s": exato["tempo_ate_timeout_s"] if exato["tempo_ate_timeout_s"] is not None else "",
                        "valor_otimo": exato["valor_otimo"] if exato["valor_otimo"] is not None else "",
                        "erro_exato": exato.get("erro") or "",
                        "tempo_alternativo_s": tempo_alternativo,
                        "valor_guloso": alternativo["valor_guloso"],
                        "valor_alternativo": alternativo["valor"],
                        "qualidade_alternativo_pct": qualidade,
                        "passagens_busca_local": alternativo["passagens"],
                        "convergiu_busca_local": alternativo["convergiu"],
                    }
                )

                if exato["status"] == "timeout":
                    print(f"    exato: TIMEOUT ({args.time_limit:.2f} s); alternativo: {alternativo['valor']}")
                elif exato["status"] == "concluido":
                    print(
                        f"    exato: {exato['valor_otimo']} em {exato['tempo_s']:.4f} s; "
                        f"alternativo: {alternativo['valor']} em {tempo_alternativo:.6f} s"
                    )
                else:
                    print(f"    erro no exato: {exato['erro']}")

    resumo = resumir_resultados(linhas)
    escrever_csv(diretorio / "resultados_por_instancia.csv", CAMPOS_DETALHADOS, linhas)
    escrever_csv(diretorio / "resumo.csv", CAMPOS_RESUMO, resumo)
    gerar_graficos(resumo, diretorio)

    configuracao = {
        "tamanhos": args.sizes,
        "densidades": args.densities,
        "instancias_por_configuracao": args.instances,
        "semente_base": args.seed,
        "peso_minimo": args.weight_min,
        "peso_maximo": args.weight_max,
        "limite_tempo_exato_s": args.time_limit,
        "max_passes": args.max_passes if args.max_passes is not None else "n (padrao)",
        "observacao": "Os algoritmos sao deterministas; as sementes geram instancias distintas.",
    }
    (diretorio / "configuracao.json").write_text(
        json.dumps(configuracao, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    imprimir_resumo(resumo, args.time_limit)
    print(f"\nArquivos salvos em: {diretorio.resolve()}")
    print("- resultados_por_instancia.csv")
    print("- resumo.csv")
    print("- tempo_medio.svg")
    print("- qualidade_alternativo.svg")
    print("- configuracao.json")

    return linhas, resumo


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compara os algoritmos exato e alternativo para Maximum Cut."
    )
    parser.add_argument(
        "--sizes",
        type=parse_lista_int,
        default=[8, 10, 12, 14, 16, 18, 20, 22, 30, 40],
        help="Tamanhos n separados por virgula (padrao: 8,10,12,14,16,18,20,22).",
    )
    parser.add_argument(
        "--densities",
        type=parse_lista_float,
        default=[0.50],
        help="Densidades entre 0 e 1, separadas por virgula (padrao: 0.50).",
    )
    parser.add_argument(
        "--instances",
        type=int,
        default=3,
        help="Quantidade de grafos diferentes por tamanho e densidade (padrao: 3).",
    )
    parser.add_argument(
        "--time-limit",
        type=float,
        default=120.0,
        help="Limite em segundos para cada execucao exata (padrao: 5).",
    )
    parser.add_argument(
        "--max-passes",
        type=int,
        default=None,
        help="Limite de passagens da busca local; por padrao, utiliza n.",
    )
    parser.add_argument("--seed", type=int, default=20261207, help="Semente base dos grafos.")
    parser.add_argument("--weight-min", type=int, default=1, help="Peso minimo das arestas (padrao: 1).")
    parser.add_argument("--weight-max", type=int, default=10, help="Peso maximo das arestas (padrao: 10).")
    parser.add_argument("--output-dir", default="resultados", help="Diretorio de saida (padrao: resultados).")
    return parser


def main() -> None:
    parser = criar_parser()
    args = parser.parse_args()

    if args.instances <= 0:
        parser.error("--instances deve ser maior que zero.")
    if args.time_limit <= 0:
        parser.error("--time-limit deve ser maior que zero.")
    if args.max_passes is not None and args.max_passes < 0:
        parser.error("--max-passes nao pode ser negativo.")
    if args.weight_min < 0 or args.weight_max < args.weight_min:
        parser.error("A faixa de pesos deve satisfazer 0 <= weight-min <= weight-max.")

    mp.freeze_support()
    try:
        executar_experimentos(args)
    except KeyboardInterrupt:
        print("\nExperimentos interrompidos pelo usuario. Resultados parciais podem nao ter sido salvos.")
        sys.exit(130)


if __name__ == "__main__":
    main()
