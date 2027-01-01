# Conecta Controle

[English](README.md) · **Português**

Conecta um controle de PlayStation ao Linux por Bluetooth **do jeito certo**, com um botão só.

<p align="center">
  <img src="docs/conectando.png" width="300" alt="Janela pedindo para segurar SHARE + PS">
  <img src="docs/conectado.png" width="300" alt="Janela com o controle conectado">
</p>

## O problema

Depois de usar o controle no PS4 (ou de ligá-lo por cabo), ele pode voltar ao PC com o
pareamento pela metade. Parece conectado, mas os botões não funcionam, porque o Linux não
guardou a chave dele (`Bonded: no`) e recusa a conexão:

```
Rejected connection from !bonded device
```

O programa apaga esse registro incompleto e refaz o pareamento inteiro. A proteção do
Bluetooth continua ligada, sem mexer em nenhum arquivo do sistema.

## Instalar

```bash
git clone https://github.com/yberudev/ConectaControle.git
cd ConectaControle
./instala.sh
```

Não pede senha. Depois procure por **Conecta Controle** no menu. Para remover:
`./instala.sh --remove`.

Precisa de `python3-gi`, `gir1.2-gtk-3.0` e `bluez`, que já vêm no Linux Mint.

## Usar

1. Desligue o PS4 (da tomada, se ele acordar sozinho) e tire o cabo do controle.
2. Abra o programa e clique em **Conectar**.
3. Segure **SHARE + PS** por uns 5 segundos, até a luz piscar rápido, em pares.
4. Espere aparecer **Controle conectado**.

O controle só guarda um aparelho de cada vez: sempre que o usar no PS4, repita estes passos
ao voltar ao PC. E, ao voltar ao PS4, ligue-o lá com o cabo uma vez.

No terminal:

```bash
conecta-controle --terminal   # faz tudo no terminal
conecta-controle --estado     # só mostra como o controle está
```

## O que ele faz

1. Liga o Bluetooth, se estiver desligado.
2. Se o controle já estiver bem conectado, não mexe em nada.
3. Pede para tirar o cabo e solta a conexão errada.
4. Espera o controle piscar. Só então apaga o pareamento antigo, e só o dele.
5. Pareia, marca como confiável, conecta e confere se os botões apareceram e se a conexão dura.

Testado no Linux Mint 22.3 com um DualShock 4 (PS4) e um DualSense (PS5). No do PS5, o botão é
**Create + PS**. Depois de pareado, basta apertar **PS** para o controle voltar ao PC.

## Testes

```bash
python3 testes/testa.py
```

Usam um Bluetooth de mentira; não mexem no do PC.

## Licença

[GPL-3.0](LICENSE). Projeto independente, sem ligação com a Sony.
