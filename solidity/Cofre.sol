// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// @title Cofre — o cofre do `CONTRATO.md`, em Solidity.
///
/// Compilado para bytecode EVM e executado na MESMA máquina virtual que a
/// versão em Vyper (`vyper/cofre.vy`), com as mesmas sequências de chamadas. A
/// prova de equivalência é comparação byte a byte do estado e dos retornos.
///
/// ## `pragma 0.8.28` exato, e não `^0.8.0`
///
/// A faixa `^0.8.0` deixaria o compilador escolher a versão, e escolhas
/// diferentes geram bytecode diferente — o que transformaria a comparação com o
/// Vyper numa comparação de versões de compilador.
///
/// Fixar também documenta a decisão: **tudo a partir de 0.8.0 reverte em
/// estouro de inteiro por padrão**. Antes disso, `type(int256).max + 1` dava a
/// volta em silêncio, e metade dos contratos da época usava a biblioteca
/// `SafeMath` para evitar isso. A verificação virou parte da linguagem, e é por
/// isso que este arquivo não tem `SafeMath` nem `unchecked`.
///
/// ## O saldo é `int256`, e isso é a escolha central
///
/// Com `uint256` as duas linguagens concordariam trivialmente. O interesse está
/// em divisão e resto **com sinal**, onde a EVM tem `SDIV` e `SMOD` com
/// semântica própria, e cada linguagem decide se a expõe ou a reescreve.
contract Cofre {
    int256 public saldo;
    uint256 public operacoes;

    /// `taxa` em pontos-base: 250 = 2,5 %. O limite inferior existe para que
    /// `render` não troque o sinal do saldo por acidente — ver `CONTRATO.md`.
    int256 private constant BASE = 10000;

    // ----------------------------------------------------------------- erros
    //
    // `error` em vez de `require` com string, e a razão é medível: um
    // `require(cond, "mensagem")` grava a string no bytecode, e a comparação
    // com o Vyper passaria a medir o tamanho do texto de erro em vez da lógica.
    //
    // Erros customizados são quatro bytes de seletor. E, mais importante para
    // este projeto: o seletor é **determinístico** a partir da assinatura, o
    // que permite ao harness comparar QUAL erro cada implementação levantou,
    // não só que ela reverteu.
    error ValorNaoPositivo();
    error TaxaAbaixoDoLimite();
    error DivisaoPorZero();

    function depositar(int256 v) external returns (int256) {
        if (v <= 0) revert ValorNaoPositivo();
        saldo += v;
        operacoes += 1;
        return saldo;
    }

    function sacar(int256 v) external returns (int256) {
        if (v <= 0) revert ValorNaoPositivo();
        saldo -= v;
        operacoes += 1;
        return saldo;
    }

    /// Rende `taxa` pontos-base sobre o saldo.
    ///
    /// A ordem é `saldo * taxa / BASE`: multiplicar ANTES de dividir é a única
    /// ordem que preserva precisão em aritmética inteira. Inverter daria zero
    /// para qualquer taxa abaixo de 10000, porque `taxa / BASE` é divisão
    /// inteira.
    ///
    /// E o produto intermediário pode estourar `int256` para saldos grandes —
    /// o que é correto que reverta, e é um dos eixos que o fuzzer diferencial
    /// compara: as duas linguagens têm de reverter nos MESMOS casos.
    function render(int256 taxa) external returns (int256) {
        if (taxa < -BASE) revert TaxaAbaixoDoLimite();
        saldo += (saldo * taxa) / BASE;
        operacoes += 1;
        return saldo;
    }

    /// Divisão com sinal.
    ///
    /// Em Solidity, `/` sobre `int256` compila para `SDIV`, que **trunca para
    /// zero**: `-7 / 2` é `-3`, e não `-4`. É diferente do `//` do Python, que
    /// arredonda para baixo, e é o comportamento que o fuzzer compara contra o
    /// Vyper.
    function dividir(int256 n) external returns (int256) {
        if (n == 0) revert DivisaoPorZero();
        saldo = saldo / n;
        operacoes += 1;
        return saldo;
    }

    /// Resto com sinal.
    ///
    /// `%` sobre `int256` compila para `SMOD`, cujo resultado tem o sinal do
    /// **dividendo**: `-7 % 2` é `-1`. O `%` do Python daria `1`, porque lá o
    /// sinal segue o divisor.
    function resto(int256 n) external returns (int256) {
        if (n == 0) revert DivisaoPorZero();
        saldo = saldo % n;
        operacoes += 1;
        return saldo;
    }

    /// Lê o estado inteiro numa chamada.
    ///
    /// Existe para o harness diferencial: duas leituras separadas poderiam
    /// pegar estados de blocos diferentes num nó real, e aqui a função garante
    /// que os dois campos vêm do mesmo instante.
    function estado() external view returns (int256, uint256) {
        return (saldo, operacoes);
    }
}
