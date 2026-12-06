# Maximum Cut — Problemas e Algoritmos

Implementação em Python de duas estratégias para o problema **Maximum Cut (Corte Máximo)** em grafos não direcionados e ponderados:

1. **Algoritmo exato:** enumeração exaustiva com redução por simetria.
2. **Algoritmo alternativo:** construção gulosa seguida de busca local limitada.

O objetivo do projeto é comparar uma abordagem que garante encontrar uma solução ótima com outra que busca uma solução de boa qualidade utilizando menos esforço computacional.

## 1. Estrutura dos arquivos

```text
.
├── README.md
├── maximum_cut_exato.py
└── maximum_cut_alternativo.py
```

Os dois programas são independentes e podem ser executados separadamente. Ambos incluem exemplos de uso e testes básicos com `assert`.

## 2. Requisitos

- Python **3.10 ou superior**.
- Nenhuma biblioteca externa é necessária.

Confira a versão instalada:

```bash
python --version
```

## 3. Modelo de entrada

O grafo é representado por:

- `n`: quantidade de vértices;
- `arestas`: coleção de tuplas no formato `(u, v, peso)`.

Os vértices são identificados por inteiros de `0` até `n - 1`. Cada tupla representa uma aresta não direcionada entre `u` e `v`, com o peso informado.

Exemplo:

```python
n = 4

arestas = [
    (0, 1, 4),  # A-B
    (0, 2, 3),  # A-C
    (0, 3, 2),  # A-D
    (1, 2, 1),  # B-C
    (1, 3, 5),  # B-D
    (2, 3, 4)   # C-D
]
```

### Hipóteses adotadas

- O grafo é não direcionado.
- Os pesos são números inteiros não negativos.
- Arestas paralelas são permitidas e consideradas separadamente.
- Laços, isto é, arestas `(u, u, peso)`, são aceitos, mas não contribuem para o corte.
- A quantidade de vértices deve ser um inteiro positivo.
- Os extremos de cada aresta devem estar no intervalo `0` a `n - 1`.

A hipótese de pesos não negativos é importante para a garantia de aproximação apresentada para o algoritmo alternativo. O algoritmo exato também valida essa mesma condição para manter uma interface consistente entre os programas.

## 4. Definição do Maximum Cut

O problema consiste em dividir o conjunto de vértices `V` em dois grupos disjuntos, `A` e `B`, de modo a maximizar a soma dos pesos das arestas que conectam vértices de grupos diferentes.

Uma aresta `(u, v, peso)` contribui para o corte quando exatamente um de seus extremos pertence ao grupo `A` (e, portanto, o outro pertence ao grupo `B`). O valor do corte é:

\[
C(A,B)=\sum_{\{u,v\}\in E,\ u\in A,\ v\in B} w(u,v)
\]

O objetivo é encontrar uma partição cujo valor seja máximo.

## 5. Algoritmo exato — enumeração com redução por simetria

Arquivo: `maximum_cut_exato.py`.

O algoritmo enumera todas as partições distintas e calcula o valor de cada corte. Para evitar avaliar duas vezes a mesma partição, fixa o vértice `0` no grupo A.

Essa redução é válida porque inverter os grupos não altera as arestas que atravessam o corte: `(A, B)` e `(B, A)` representam o mesmo corte. Assim, em vez de avaliar `2ⁿ` atribuições, são avaliadas `2ⁿ⁻¹` partições.

A implementação representa as escolhas dos demais vértices com uma máscara de bits:

- bit `0`: vértice no grupo A;
- bit `1`: vértice no grupo B;
- vértice `0`: fixado no grupo A.

Como todas as partições distintas são avaliadas, o algoritmo **garante encontrar uma solução ótima**.

### Complexidade

Se `n` é o número de vértices e `m` é o número de arestas, cada uma das `2ⁿ⁻¹` partições é avaliada percorrendo as `m` arestas. Considerando também a reconstrução da partição, uma expressão geral é:

\[
O\left(2^{n-1}(m+1)+n\right)
\]

Para grafos com pelo menos uma aresta, a expressão usual simplificada é:

\[
O\left(2^{n-1}\cdot m\right)
\]

O crescimento exponencial torna essa abordagem mais adequada a instâncias pequenas.

### Executar

```bash
python maximum_cut_exato.py
```

### Usar em outro programa

```python
from maximum_cut_exato import maximum_cut_exato

n = 4
arestas = [
    (0, 1, 4),
    (0, 2, 3),
    (0, 3, 2),
    (1, 2, 1),
    (1, 3, 5),
    (2, 3, 4)
]

resultado = maximum_cut_exato(n, arestas)

print("Grupo A:", sorted(resultado["grupo_a"]))
print("Grupo B:", sorted(resultado["grupo_b"]))
print("Valor do corte:", resultado["valor"])
```

A função retorna um dicionário com as chaves:

- `grupo_a`: conjunto de vértices do grupo A;
- `grupo_b`: conjunto de vértices do grupo B;
- `valor`: valor ótimo do corte.

## 6. Algoritmo alternativo — guloso + busca local limitada

Arquivo: `maximum_cut_alternativo.py`.

O algoritmo é composto por duas etapas.

### 6.1 Construção gulosa

Os vértices são processados em ordem crescente. O vértice `0` é colocado inicialmente no grupo A. Para cada vértice seguinte, são somados os pesos das arestas que o conectam aos vértices já posicionados em cada grupo.

- Colocar o vértice em A acrescenta ao corte as arestas que o conectam ao grupo B.
- Colocar o vértice em B acrescenta ao corte as arestas que o conectam ao grupo A.

O algoritmo escolhe a opção que produz a maior contribuição imediata. Em caso de empate, coloca o vértice no grupo A.

Para pesos não negativos, essa construção garante um corte com valor de pelo menos metade do peso total das arestas sem laços.

### 6.2 Busca local

Depois da construção gulosa, o algoritmo tenta melhorar a partição movendo um vértice de um grupo para o outro.

Para um vértice `v`, o ganho de movê-lo é:

\[
\Delta(v)=W_{\text{interno}}(v)-W_{\text{externo}}(v)
\]

Em que:

- `W_interno(v)` é a soma dos pesos das arestas que conectam `v` a vértices do mesmo grupo;
- `W_externo(v)` é a soma dos pesos das arestas que conectam `v` a vértices do outro grupo.

O movimento é realizado somente quando `Δ(v) > 0`. Os vértices são examinados em ordem crescente, e cada movimento aceito altera imediatamente a partição considerada pelos próximos vértices.

A busca termina quando uma passagem completa não realiza nenhum movimento ou quando atinge o limite `max_passes`.

### Garantia de qualidade

Seja `W` a soma dos pesos das arestas sem laços e `OPT` o valor de um corte ótimo. A construção gulosa garante:

\[
C_{\text{guloso}}\geq \frac{W}{2}
\]

Como a busca local aceita apenas movimentos que aumentam estritamente o valor do corte:

\[
C_{\text{final}}\geq C_{\text{guloso}}
\]

Além disso, `OPT ≤ W`. Portanto:

\[
\boxed{C_{\text{final}}\geq \frac{OPT}{2}}
\]

Essa é uma garantia de pelo menos metade do valor ótimo, válida sob a hipótese de pesos não negativos. O algoritmo não garante encontrar a solução ótima.

### Complexidade

Com `P` passagens máximas na busca local:

\[
O((P+1)(n+m))
\]

A construção gulosa percorre os vértices e suas listas de adjacência. Cada passagem da busca local também percorre os vértices e suas arestas incidentes. O valor padrão de `max_passes` é `n`.

### Executar

```bash
python maximum_cut_alternativo.py
```

### Usar em outro programa

```python
from maximum_cut_alternativo import maximum_cut_alternativo

n = 4
arestas = [
    (0, 1, 4),
    (0, 2, 3),
    (0, 3, 2),
    (1, 2, 1),
    (1, 3, 5),
    (2, 3, 4)
]

resultado = maximum_cut_alternativo(n, arestas, max_passes=10)

print("Grupo A:", sorted(resultado["grupo_a"]))
print("Grupo B:", sorted(resultado["grupo_b"]))
print("Valor inicial (guloso):", resultado["valor_guloso"])
print("Valor final:", resultado["valor"])
print("Passagens executadas:", resultado["passagens"])
print("Busca local convergiu:", resultado["convergiu"])
```

O parâmetro `max_passes` é opcional:

- Se omitido, utiliza `n` passagens.
- Se for `0`, a busca local não executa passagens e o resultado permanece igual ao da construção gulosa.
- Deve ser um inteiro não negativo.

A função retorna um dicionário com:

- `grupo_a` e `grupo_b`: partição encontrada;
- `valor_guloso`: valor antes da busca local;
- `valor`: valor final do corte;
- `peso_total_sem_lacos`: soma dos pesos das arestas sem laços;
- `passagens`: quantidade de passagens executadas;
- `convergiu`: indica se uma passagem completa terminou sem movimentos;
- `limite_passagens`: limite utilizado.

Quando `convergiu` é `True`, a solução é um ótimo local em relação à operação de mover um único vértice. Isso não significa necessariamente que seja um ótimo global. Quando o limite é atingido antes dessa condição, `convergiu` permanece `False`.

## 7. Testes incluídos

Cada arquivo possui uma função `executar_testes()` com verificações por `assert`. Os testes cobrem, entre outros casos:

- o grafo ponderado de exemplo;
- grafos com um ou dois vértices;
- grafos sem arestas;
- arestas paralelas;
- laços;
- limite zero de passagens no algoritmo alternativo;
- validação de limite negativo.

Ao executar cada arquivo diretamente, os testes são executados antes da apresentação do exemplo.

Para executar os programas:

```bash
python maximum_cut_exato.py
python maximum_cut_alternativo.py
```

Os testes incluídos são verificações básicas de funcionamento; eles não substituem uma avaliação experimental abrangente nem constituem uma prova formal de correção.

## 8. Comparação entre os algoritmos

| Característica | Exato | Alternativo |
|---|---|---|
| Estratégia | Enumeração com simetria | Guloso + busca local |
| Encontra sempre o ótimo? | Sim | Não |
| Garantia | Optimalidade | Pelo menos `OPT / 2` para pesos não negativos |
| Tempo | Exponencial | Polinomial para limite `P` polinomial |
| Uso indicado | Instâncias pequenas | Instâncias maiores |

Para comparar experimentalmente as implementações, utilize as mesmas instâncias nos dois programas e registre, no mínimo, o tempo de execução e o valor do corte obtido. A qualidade do resultado alternativo pode ser calculada quando o ótimo for conhecido:

\[
\text{Qualidade (\%)}=\frac{C_{\text{alternativo}}}{C_{\text{ótimo}}}\times 100
\]

Essa métrica só pode ser calculada diretamente quando o valor ótimo é conhecido e é diferente de zero.

## 9. Observações

- Os algoritmos utilizam a mesma convenção de entrada: `n` e uma coleção de tuplas `(u, v, peso)`.
- Os identificadores dos vértices são inteiros entre `0` e `n - 1`.
- A ordem dos vértices influencia a construção gulosa e a trajetória da busca local; nesta implementação, a ordem é crescente e determinística.
- A busca local utiliza movimentos de um vértice por vez. Ela não examina todas as possíveis trocas de grupos nem garante optimalidade global.
- Os tempos medidos devem ser obtidos em execuções reais e no mesmo ambiente para permitir uma comparação justa.

## 10. Contexto acadêmico

Projeto prático da disciplina **Problemas e Algoritmos**, do curso de Engenharia de Computação. O trabalho aborda modelagem do Maximum Cut, implementação de algoritmos exato e alternativo, análise de complexidade e comparação experimental.
