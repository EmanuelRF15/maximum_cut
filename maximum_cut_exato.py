"""Maximum Cut: avaliacao de cortes e algoritmo exato por enumeracao.

Hipoteses adotadas:
- Grafo nao direcionado.
- Pesos inteiros nao negativos.
- Vertices identificados por inteiros de 0 ate n - 1.
- Arestas representadas por tuplas (u, v, peso).
- Arestas paralelas sao permitidas e consideradas separadamente.
- Lacos (u == v) nao contribuem para o corte.

O algoritmo exato fixa o vertice 0 no grupo A para eliminar a duplicidade
entre uma particao e sua inversao. Assim, avalia 2 ** (n - 1) cortes.
"""

import time
from typing import Iterable, Sequence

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
        # A aresta cruza o corte quando exatamente uma extremidade esta em A.
        if (u in grupo_a) != (v in grupo_a):
            valor += peso

    return valor


def maximum_cut_exato(n: int, arestas: Iterable[Aresta]) -> dict:
    """Encontra uma particao de valor maximo por enumeracao com simetria.

    Retorna um dicionario com:
        grupo_a: conjunto de vertices do grupo A;
        grupo_b: conjunto de vertices do grupo B;
        valor: valor do corte maximo.

    Complexidade de tempo: O(2 ** (n - 1) * m), para m >= 1,
    considerando operacoes aritmeticas e de bits como custo constante.
    """
    arestas_validas = validar_instancia(n, arestas)

    melhor_valor = -1
    melhor_mascara = 0

    # Existem 2 ** (n - 1) mascaras: o vertice 0 fica fixo em A.
    for mascara in range(1 << (n - 1)):
        valor = 0

        for u, v, peso in arestas_validas:
            # O vertice 0 e fixado no grupo A (lado 0).
            # Para os demais, o bit 0 representa A e o bit 1 representa B.
            lado_u = 0 if u == 0 else (mascara >> (u - 1)) & 1
            lado_v = 0 if v == 0 else (mascara >> (v - 1)) & 1

            if lado_u != lado_v:
                valor += peso

        if valor > melhor_valor:
            melhor_valor = valor
            melhor_mascara = mascara

    # Reconstrucao da particao que produziu o melhor valor.
    grupo_a = {0}
    grupo_b = set()

    for vertice in range(1, n):
        bit = (melhor_mascara >> (vertice - 1)) & 1

        if bit == 0:
            grupo_a.add(vertice)
        else:
            grupo_b.add(vertice)

    return {
        "grupo_a": grupo_a,
        "grupo_b": grupo_b,
        "valor": melhor_valor,
    }


def executar_testes() -> None:
    """Executa testes basicos para validar as funcoes implementadas."""
    arestas_exemplo = [
        (0, 1, 4),
        (0, 2, 3),
        (0, 3, 2),
        (1, 2, 1),
        (1, 3, 5),
        (2, 3, 4),
    ]

    # Exemplo principal: {0, 3} | {1, 2} tem valor 16.
    assert calcular_valor_corte(4, arestas_exemplo, {0, 3}) == 16
    resultado = maximum_cut_exato(4, arestas_exemplo)
    assert resultado["valor"] == 16
    assert resultado["grupo_a"] == {0, 3}
    assert resultado["grupo_b"] == {1, 2}

    # Um unico vertice nao possui arestas atravessando a particao.
    assert maximum_cut_exato(1, [])["valor"] == 0

    # Dois vertices conectados: separar os vertices corta a aresta.
    assert maximum_cut_exato(2, [(0, 1, 7)])["valor"] == 7

    # Grafo sem arestas.
    assert maximum_cut_exato(4, [])["valor"] == 0

    # Arestas paralelas sao somadas separadamente.
    assert maximum_cut_exato(2, [(0, 1, 3), (0, 1, 5)])["valor"] == 8

    # Laco nao atravessa o corte.
    assert calcular_valor_corte(2, [(0, 0, 9), (0, 1, 4)], {0}) == 4

    print("Todos os testes passaram!")


def main() -> None:
    """Executa os testes e apresenta o exemplo do Maximum Cut."""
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
    resultado = maximum_cut_exato(n, arestas)
    tempo_execucao = time.perf_counter() - inicio

    print("\nResultado do algoritmo exato:")
    print("Quantidade de vertices:", n)
    print("Quantidade de arestas:", len(arestas))
    print("Soma total dos pesos:", sum(peso for _, _, peso in arestas))
    print("Grupo A:", sorted(resultado["grupo_a"]))
    print("Grupo B:", sorted(resultado["grupo_b"]))
    print("Valor do corte:", resultado["valor"])
    print(f"Tempo de execucao (segundos): {tempo_execucao:.9f}")
    print(f"Tempo de execucao (milissegundos): {tempo_execucao * 1000:.6f}")


if __name__ == "__main__":
    main()
