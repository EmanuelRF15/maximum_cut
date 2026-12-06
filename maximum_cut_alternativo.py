"""Maximum Cut: algoritmo guloso combinado com busca local limitada.

Hipoteses adotadas:
- Grafo nao direcionado.
- Pesos inteiros nao negativos.
- Vertices identificados por inteiros de 0 ate n - 1.
- Arestas representadas por tuplas (u, v, peso).
- Arestas paralelas sao permitidas e consideradas separadamente.
- Lacos (u == v) nao contribuem para o corte e sao ignorados na busca.

Estrategia:
1. Construcao gulosa: adiciona os vertices em ordem crescente. Cada vertice
   vai para o grupo que maximiza o peso das arestas que ele cria com os
   vertices ja posicionados.
2. Busca local: percorre os vertices e move um vertice quando a mudanca
   aumenta estritamente o valor do corte. A busca executa no maximo P passagens.

Garantia para pesos nao negativos:
- A construcao gulosa produz um corte de valor pelo menos W/2, em que W e
  a soma dos pesos das arestas sem lacos.
- A busca local aceita somente movimentos que melhoram o corte, portanto
  nunca reduz esse valor. Como OPT <= W, o resultado final e pelo menos OPT/2.

Complexidade, com P passagens:
- Tempo: O((P + 1) * (n + m)).
- Espaco auxiliar: O(n + m), para os lados dos vertices e a lista de adjacencia.
"""

import time
from typing import Iterable

Aresta = tuple[int, int, int]


def validar_instancia(n: int, arestas: Iterable[Aresta]) -> list[Aresta]:
    """Valida e retorna uma lista de arestas no formato (u, v, peso)."""
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError("A quantidade de vertices deve ser um inteiro positivo.")

    arestas_validas: list[Aresta] = []

    try:
        iterador = iter(arestas)
    except TypeError as exc:
        raise ValueError("As arestas devem ser uma colecao iteravel.") from exc

    for indice, aresta in enumerate(iterador):
        try:
            u, v, peso = aresta
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Aresta invalida na posicao {indice}: esperado (u, v, peso)."
            ) from exc

        if not isinstance(u, int) or isinstance(u, bool) or not 0 <= u < n:
            raise ValueError(f"Vertice u invalido na aresta {indice}: {u!r}.")

        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < n:
            raise ValueError(f"Vertice v invalido na aresta {indice}: {v!r}.")

        if not isinstance(peso, int) or isinstance(peso, bool) or peso < 0:
            raise ValueError(
                f"Peso invalido na aresta {indice}: use um inteiro nao negativo."
            )

        arestas_validas.append((u, v, peso))

    return arestas_validas


def construir_lista_adjacencia(
    n: int, arestas: Iterable[Aresta]
) -> list[list[tuple[int, int]]]:
    """Constroi uma lista de adjacencia; cada item e (vizinho, peso).

    Lacos sao ignorados porque nunca atravessam um corte.
    Arestas paralelas permanecem como entradas separadas.
    """
    adjacencia: list[list[tuple[int, int]]] = [[] for _ in range(n)]

    for u, v, peso in arestas:
        if u == v:
            continue
        adjacencia[u].append((v, peso))
        adjacencia[v].append((u, peso))

    return adjacencia


def calcular_valor_corte(
    n: int, arestas: Iterable[Aresta], grupo_a: Iterable[int]
) -> int:
    """Calcula a soma dos pesos das arestas que atravessam a particao.

    O grupo B e formado automaticamente pelos vertices que nao estao em A.
    """
    arestas_validas = validar_instancia(n, arestas)

    try:
        grupo_a = set(grupo_a)
    except TypeError as exc:
        raise ValueError("O grupo A deve ser uma colecao de vertices.") from exc

    for vertice in grupo_a:
        if (
            not isinstance(vertice, int)
            or isinstance(vertice, bool)
            or not 0 <= vertice < n
        ):
            raise ValueError(f"Vertice invalido no grupo A: {vertice!r}.")

    valor = 0
    for u, v, peso in arestas_validas:
        if (u in grupo_a) != (v in grupo_a):
            valor += peso

    return valor


def construir_solucao_gulosa(
    n: int, adjacencia: list[list[tuple[int, int]]]
) -> list[int]:
    """Constroi uma particao gulosa.

    Retorna uma lista `lado`, em que 0 representa o grupo A e 1 representa
    o grupo B. O vertice 0 e fixado inicialmente em A apenas para tornar
    a construcao deterministica; isso nao afeta a garantia do algoritmo.
    Em caso de empate, o vertice e colocado em A.
    """
    lado = [-1] * n  # -1 significa que o vertice ainda nao foi inserido.
    lado[0] = 0

    for vertice in range(1, n):
        peso_para_a = 0
        peso_para_b = 0

        # Considera apenas vizinhos que ja foram posicionados.
        for vizinho, peso in adjacencia[vertice]:
            if lado[vizinho] == 0:
                peso_para_a += peso
            elif lado[vizinho] == 1:
                peso_para_b += peso

        # Colocar em A corta as arestas para B; colocar em B corta as
        # arestas para A. Escolhemos a maior contribuicao imediata.
        if peso_para_b >= peso_para_a:
            lado[vertice] = 0
        else:
            lado[vertice] = 1

    return lado


def calcular_valor_por_lados(
    arestas: list[Aresta], lado: list[int]
) -> int:
    """Calcula o valor do corte a partir da lista de grupos (0 ou 1)."""
    valor = 0
    for u, v, peso in arestas:
        if lado[u] != lado[v]:
            valor += peso
    return valor


def buscar_melhorias_locais(
    adjacencia: list[list[tuple[int, int]]],
    lado: list[int],
    max_passes: int,
) -> tuple[int, bool]:
    """Melhora a particao movendo vertices com ganho estritamente positivo.

    O ganho de mover um vertice e:
        ganho = peso_das_arestas_internas - peso_das_arestas_externas

    A funcao retorna (quantidade_de_passagens, convergiu).
    Convergiu sera True quando uma passagem completa nao fizer movimentos.
    """
    n = len(lado)
    passagens = 0
    convergiu = False

    for _ in range(max_passes):
        houve_mudanca = False

        # Cada vertice e examinado uma vez por passagem.
        for vertice in range(n):
            peso_interno = 0
            peso_externo = 0

            for vizinho, peso in adjacencia[vertice]:
                if lado[vizinho] == lado[vertice]:
                    peso_interno += peso
                else:
                    peso_externo += peso

            ganho = peso_interno - peso_externo

            # Mover o vertice altera o corte exatamente por esse ganho.
            if ganho > 0:
                lado[vertice] = 1 - lado[vertice]
                houve_mudanca = True

        passagens += 1

        # Uma passagem sem movimentos encontrou um otimo local
        # em relacao a movimentos de um unico vertice.
        if not houve_mudanca:
            convergiu = True
            break

    return passagens, convergiu


def maximum_cut_alternativo(
    n: int,
    arestas: Iterable[Aresta],
    max_passes: int | None = None,
) -> dict:
    """Executa o algoritmo guloso seguido de busca local limitada.

    Args:
        n: quantidade de vertices.
        arestas: iteravel de tuplas (u, v, peso).
        max_passes: maximo de passagens pela lista de vertices na busca local.
            Por padrao, utiliza n passagens. Deve ser um inteiro >= 0.

    Retorna um dicionario com:
        grupo_a: conjunto de vertices do grupo A;
        grupo_b: conjunto de vertices do grupo B;
        valor: valor do corte depois da busca local;
        valor_guloso: valor antes da busca local;
        peso_total_sem_lacos: soma dos pesos das arestas que podem cruzar o corte;
        passagens: quantidade de passagens executadas;
        convergiu: True se uma passagem completa nao encontrou melhoria;
        limite_passagens: limite utilizado na busca local.
    """
    arestas_validas = validar_instancia(n, arestas)

    if max_passes is None:
        max_passes = n

    if (
        not isinstance(max_passes, int)
        or isinstance(max_passes, bool)
        or max_passes < 0
    ):
        raise ValueError("max_passes deve ser um inteiro nao negativo.")

    adjacencia = construir_lista_adjacencia(n, arestas_validas)

    # Etapa 1: construcao gulosa.
    lado = construir_solucao_gulosa(n, adjacencia)
    valor_guloso = calcular_valor_por_lados(arestas_validas, lado)

    # Etapa 2: busca local com limite de passagens.
    passagens, convergiu = buscar_melhorias_locais(
        adjacencia, lado, max_passes
    )
    valor_final = calcular_valor_por_lados(arestas_validas, lado)

    grupo_a = {v for v in range(n) if lado[v] == 0}
    grupo_b = {v for v in range(n) if lado[v] == 1}
    peso_total_sem_lacos = sum(
        peso for u, v, peso in arestas_validas if u != v
    )

    # Verificacao interna da garantia da construcao gulosa e da monotonicidade.
    # Como os pesos sao inteiros, 2 * valor >= peso_total equivale a valor >= W/2.
    assert 2 * valor_guloso >= peso_total_sem_lacos
    assert valor_final >= valor_guloso

    return {
        "grupo_a": grupo_a,
        "grupo_b": grupo_b,
        "valor": valor_final,
        "valor_guloso": valor_guloso,
        "peso_total_sem_lacos": peso_total_sem_lacos,
        "passagens": passagens,
        "convergiu": convergiu,
        "limite_passagens": max_passes,
    }


def executar_testes() -> None:
    """Executa testes basicos e verifica as garantias do algoritmo."""
    arestas_exemplo = [
        (0, 1, 4),
        (0, 2, 3),
        (0, 3, 2),
        (1, 2, 1),
        (1, 3, 5),
        (2, 3, 4),
    ]

    resultado = maximum_cut_alternativo(4, arestas_exemplo)
    assert resultado["valor"] == 16
    assert resultado["valor"] >= resultado["valor_guloso"]
    assert resultado["grupo_a"] | resultado["grupo_b"] == {0, 1, 2, 3}
    assert resultado["grupo_a"] & resultado["grupo_b"] == set()

    # Um unico vertice.
    resultado = maximum_cut_alternativo(1, [])
    assert resultado["valor"] == 0

    # Dois vertices conectados: o guloso deve separar os extremos.
    resultado = maximum_cut_alternativo(2, [(0, 1, 7)])
    assert resultado["valor"] == 7

    # Grafo sem arestas: a busca deve convergir sem movimentos.
    resultado = maximum_cut_alternativo(4, [])
    assert resultado["valor"] == 0
    assert resultado["convergiu"] is True

    # Arestas paralelas sao consideradas separadamente; lacos nao contam.
    arestas_paralelas = [(0, 0, 9), (0, 1, 3), (0, 1, 5)]
    resultado = maximum_cut_alternativo(2, arestas_paralelas)
    assert resultado["valor"] == 8
    assert resultado["peso_total_sem_lacos"] == 8

    # Limite zero: retorna a solucao gulosa sem executar passagens locais.
    resultado = maximum_cut_alternativo(2, [(0, 1, 7)], max_passes=0)
    assert resultado["valor"] == resultado["valor_guloso"]
    assert resultado["passagens"] == 0
    assert resultado["convergiu"] is False

    # Validacao do limite de passagens.
    try:
        maximum_cut_alternativo(2, [(0, 1, 1)], max_passes=-1)
    except ValueError:
        pass
    else:
        raise AssertionError("Era esperada uma excecao para max_passes negativo.")

    print("Todos os testes do algoritmo alternativo passaram!")


def main() -> None:
    """Executa os testes e apresenta o exemplo principal."""
    executar_testes()

    # Mesmo grafo simples e conexo nos dois algoritmos para comparacao.
    # A busca local melhora o guloso, mas nao alcanca o otimo global.
    arestas = [
        (0, 1, 8),
        (0, 3, 3),
        (0, 5, 5),
        (0, 9, 6),
        (0, 11, 3),
        (1, 4, 8),
        (1, 6, 4),
        (1, 7, 8),
        (1, 8, 10),
        (1, 9, 7),
        (1, 11, 1),
        (2, 4, 10),
        (2, 5, 1),
        (2, 6, 4),
        (2, 8, 3),
        (2, 11, 4),
        (3, 5, 5),
        (3, 7, 9),
        (3, 10, 6),
        (4, 5, 4),
        (4, 8, 6),
        (4, 10, 9),
        (6, 7, 8),
        (6, 8, 7),
        (6, 9, 8),
        (6, 10, 2),
        (7, 9, 10),
        (7, 10, 6),
        (8, 10, 9),
        (10, 11, 3),
    ]
    n = 12

    # Mede somente a execucao do algoritmo.
    inicio = time.perf_counter()
    resultado = maximum_cut_alternativo(n, arestas)
    tempo_execucao = time.perf_counter() - inicio

    print("\nResultado do algoritmo guloso + busca local:")
    print("Quantidade de vertices:", n)
    print("Quantidade de arestas:", len(arestas))
    print("Soma total dos pesos:", sum(peso for _, _, peso in arestas))
    print("Grupo A:", sorted(resultado["grupo_a"]))
    print("Grupo B:", sorted(resultado["grupo_b"]))
    print("Valor inicial (guloso):", resultado["valor_guloso"])
    print("Valor final:", resultado["valor"])
    print("Peso total das arestas sem lacos:", resultado["peso_total_sem_lacos"])
    print("Passagens da busca local:", resultado["passagens"])
    print("Busca local convergiu:", "sim" if resultado["convergiu"] else "nao")
    print(f"Tempo de execucao (segundos): {tempo_execucao:.9f}")
    print(f"Tempo de execucao (milissegundos): {tempo_execucao * 1000:.6f}")


if __name__ == "__main__":
    main()
