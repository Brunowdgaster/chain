/* exato.gp -- o cofre em aritmetica EXATA e ilimitada, como terceira voz.
 *
 *     gp -q -f gp/exato.gp
 *
 * ## Por que existe
 *
 * Ate aqui o projeto comparava Solidity com Vyper na mesma EVM. Isso e forte
 * -- mas e concordancia, nao correcao: se as duas linguagens compilassem a
 * MESMA leitura errada da especificacao, a suite ficaria verde.
 *
 * E ha um motivo concreto para desconfiar: as duas usam as mesmas instrucoes
 * SDIV e SMOD da EVM. Um erro de entendimento sobre o que essas instrucoes
 * fazem com numeros negativos apareceria identico nas duas.
 *
 * Este arquivo nao executa EVM nenhuma. Ele calcula o saldo esperado em
 * inteiros exatos de tamanho ilimitado, a partir da especificacao escrita, e
 * modela de proposito os dois lugares onde a EVM e peculiar.
 *
 * ## O ACHADO: o PARI/GP, por padrao, DISCORDA da EVM
 *
 * A primeira tentacao e escrever `a \ b` e `a % b`, que e o que qualquer um
 * escreveria. Medido nesta versao (2.17.3):
 *
 *     -7 \ 2  = -4        <-- piso
 *     -7 % 2  =  1        <-- sempre NAO-NEGATIVO
 *
 * A EVM faz o oposto nos dois casos:
 *
 *     SDIV(-7, 2) = -3    <-- trunca PARA ZERO
 *     SMOD(-7, 2) = -1    <-- sinal do DIVIDENDO
 *
 * Ou seja: a ferramenta trazida para ser a verdade exata daria a resposta
 * ERRADA se usada com os operadores obvios -- e daria errado exatamente nos
 * casos negativos, que sao os que o projeto quer testar. Uma "verdade de
 * referencia" assim seria pior que nenhuma, porque carregaria autoridade.
 *
 * As definicoes abaixo existem por isso, e nao por gosto de abstracao.
 */

BASE = 10000;
MIN256 = -2^255;
MAX256 = 2^255 - 1;

/* SDIV da EVM: trunca para zero.
 *
 * `truncate(a/b)` opera sobre o RACIONAL a/b -- em PARI a divisao de dois
 * inteiros produz um racional exato, nao um inteiro arredondado, entao nao ha
 * perda antes do truncamento. Era o ponto em que `a \ b` erraria. */
sdiv(a, b) = truncate(a/b);

/* SMOD da EVM: sinal do dividendo. Derivado do sdiv, nao do `%`. */
smod(a, b) = a - b*sdiv(a, b);

/* O Solidity 0.8 confere TODA aritmetica e reverte no estouro; o Vyper
 * tambem. Aqui o inteiro nao tem limite, entao o limite tem de ser imposto a
 * mao -- e e justamente isso que permite ver o que os dois contratos NAO
 * podem mostrar: qual seria o valor verdadeiro se nao houvesse limite. */
cabe256(x) = (x >= MIN256) && (x <= MAX256);

/* Aplica uma operacao. Devolve [ok, saldo_novo, motivo].
 *
 * Os `revert` seguem a especificacao do contrato, na mesma ordem: as guardas
 * explicitas primeiro, o estouro aritmetico depois. A ordem importa -- um
 * `dividir(0)` reverte por DivisaoPorZero e nao por estouro. */
aplica(saldo, op, arg) =
{
  my(novo);
  if (op == "depositar",
    if (arg <= 0, return([0, saldo, "ValorNaoPositivo"]));
    novo = saldo + arg;
    if (!cabe256(novo), return([0, saldo, "estouro"]));
    return([1, novo, ""])
  );
  if (op == "sacar",
    if (arg <= 0, return([0, saldo, "ValorNaoPositivo"]));
    novo = saldo - arg;
    if (!cabe256(novo), return([0, saldo, "estouro"]));
    return([1, novo, ""])
  );
  if (op == "render",
    if (arg < -BASE, return([0, saldo, "TaxaAbaixoDoLimite"]));
    /* `saldo * taxa` e conferido ANTES da divisao: no Solidity 0.8 o produto
     * intermediario estoura por si, mesmo que o resultado final caberia.
     * Modelar isso exige o produto exato -- que e precisamente o que uma
     * linguagem de inteiro limitado nao consegue calcular para decidir. */
    my(prod = saldo * arg);
    if (!cabe256(prod), return([0, saldo, "estouro no produto"]));
    novo = saldo + sdiv(prod, BASE);
    if (!cabe256(novo), return([0, saldo, "estouro"]));
    return([1, novo, ""])
  );
  if (op == "dividir",
    if (arg == 0, return([0, saldo, "DivisaoPorZero"]));
    /* O caso que so a aritmetica ilimitada enxerga: MIN256 / -1 vale 2^255,
     * que NAO cabe em int256. O Solidity 0.8 reverte com Panic(0x11). Sem o
     * cabe256 aqui, este modelo diria 2^255 e acusaria os dois contratos de
     * estarem errados -- quando o errado seria o modelo. */
    novo = sdiv(saldo, arg);
    if (!cabe256(novo), return([0, saldo, "estouro"]));
    return([1, novo, ""])
  );
  if (op == "resto",
    if (arg == 0, return([0, saldo, "DivisaoPorZero"]));
    novo = smod(saldo, arg);
    if (!cabe256(novo), return([0, saldo, "estouro"]));
    return([1, novo, ""])
  );
  error(Str("operacao desconhecida: ", op));
}

/* Roda uma sequencia e devolve [saldo_final, passos_ok, motivo].
 *
 * Para no primeiro revert, igual ao compara_sequencia do harness: depois de
 * um revert o estado dos contratos nao avanca, e continuar mediria outra
 * coisa. */
roda(seq) =
{
  my(saldo = 0, r);
  for (i = 1, #seq,
    r = aplica(saldo, seq[i][1], seq[i][2]);
    if (r[1] == 0, return([saldo, i-1, r[3]]));
    saldo = r[2];
  );
  [saldo, #seq, ""];
}

/* ------------------------------------------------------------------ saida
 *
 * O arquivo de casos e GP valido, escrito pelo lado Python. Ler codigo em vez
 * de parsear texto evita reimplementar um lexer aqui -- e, mais importante,
 * evita que um erro de parse se disfarce de divergencia de aritmetica.
 */
/* ## As chaves `{ }` nao sao estilo: sao requisito de sintaxe
 *
 * O GP le arquivos por LINHA LOGICA, e uma expressao que atravessa linhas
 * precisa estar entre chaves. Sem elas o parser para no fim da primeira linha
 * e responde:
 *
 *     ***   syntax error, unexpected end of file, expecting ',': listaCasos=[
 *     ... skipping file 'build/casos.gp'
 *
 * E o erro seguinte e pior que o primeiro: com o arquivo pulado, `listaCasos`
 * fica indefinida -- e em PARI uma variavel indefinida nao e um erro, e um
 * POLINOMIO na propria incognita. Dai o `incorrect type in gtos (t_POL)` vindo
 * de uma linha que nao tem nada de errado.
 *
 * As definicoes de funcao acima ja usavam chaves e por isso passaram. Foi a
 * lista e o laco final que quebraram, e o sintoma apontou para o lugar errado.
 *
 * O arquivo de casos tambem e emitido entre chaves, pelo mesmo motivo.
 */
{
if (type(listaCasos) != "t_VEC",
    error("gp/casos.gp nao definiu listaCasos como vetor"));

for (k = 1, #listaCasos,
  my(nome = listaCasos[k][1]);
  my(seq = listaCasos[k][2]);
  my(r = roda(seq));
  print(nome, "	", r[1], "	", r[2], "	", r[3]);
);
}
quit;
