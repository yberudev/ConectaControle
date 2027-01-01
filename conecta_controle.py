#!/usr/bin/python3
"""Conecta Controle: liga um controle de PlayStation por Bluetooth do jeito certo.

Ao ligar o controle noutro aparelho (um PS4, por exemplo) ou num cabo, ele pode
voltar ao PC com um pareamento pela metade: aparece como "conectado", mas sem a
chave guardada (Bonded: no), e o Linux recusa os botões. Este programa apaga esse
registro incompleto e refaz o pareamento inteiro.

    conecta_controle.py              abre a janela
    conecta_controle.py --terminal   faz tudo no terminal
    conecta_controle.py --estado     só mostra como o controle está
"""
import glob
import subprocess
import sys
import threading
import time

import gi
from gi.repository import Gio, GLib

BLUEZ = 'org.bluez'
ADAPTADOR = 'org.bluez.Adapter1'
APARELHO = 'org.bluez.Device1'
AGENTE = '/yberudev/ConectaControle'
SONY = '054c'
ESPERA = 120        # segundos à espera do controle
TENTATIVAS = 3      # de pareamento

CERTO, ERRADO, DESLIGADO, INCOMPLETO, NENHUM = (
    'certo', 'errado', 'desligado', 'incompleto', 'nenhum')

FRASES = {
    CERTO: ('Controle conectado', 'Está tudo certo. Pode jogar!'),
    ERRADO: ('Conectado do jeito errado',
             'O pareamento ficou pela metade. Clique em Conectar para consertar.'),
    DESLIGADO: ('Controle pareado, mas desligado',
                'Aperte o botão PS. Se ele não conectar, clique em Conectar.'),
    INCOMPLETO: ('Pareamento incompleto',
                 'Clique em Conectar para refazer do jeito certo.'),
    NENHUM: ('Nenhum controle pareado', 'Clique em Conectar para começar.'),
}
GESTO = ('Segure SHARE + PS juntos por uns 5 segundos, '
         'até a luz piscar rápido, em pares.')


class Falha(Exception):
    """Algo que a pessoa precisa saber, já em palavras simples."""


class Cancelado(Exception):
    pass


# ---------------------------------------------------------------- sistema

def cabo_ligado():
    """Há um controle da Sony ligado no USB?"""
    for pasta in glob.glob('/sys/bus/usb/devices/*/idVendor'):
        try:
            with open(pasta) as f:
                if f.read().strip() != SONY:
                    continue
            # só conta se tiver interface HID (controle, e não câmera ou celular)
            raiz = pasta.rsplit('/', 1)[0]
            for classe in glob.glob(raiz + '/*/bInterfaceClass'):
                with open(classe) as f:
                    if f.read().strip() == '03':
                        return True
        except OSError:
            pass
    return False


def entrada_pronta(endereco):
    """O Linux criou os botões (dispositivo de entrada) deste controle?"""
    try:
        with open('/proc/bus/input/devices') as f:
            return f'uniq={endereco.lower()}' in f.read().lower()
    except OSError:
        return False


def bateria(endereco):
    for pasta in glob.glob('/sys/class/power_supply/*'):
        if endereco.lower() in pasta.lower():
            try:
                with open(pasta + '/capacity') as f:
                    return int(f.read())
            except (OSError, ValueError):
                pass
    return None


def e_controle(p):
    classe = p.get('Class', 0)
    # classe "periférico" (5), tipo joystick (1) ou gamepad (2)
    if (classe >> 8) & 0x1f == 5 and (classe >> 2) & 0xf in (1, 2):
        return True
    return p.get('Icon') == 'input-gaming'


def situacao(p):
    if p is None:
        return NENHUM
    inteiro = p.get('Paired') and p.get('Bonded', p.get('Paired'))
    if p.get('Connected'):
        return CERTO if inteiro else ERRADO
    return DESLIGADO if inteiro else INCOMPLETO


# ---------------------------------------------------------------- BlueZ

class Bluez:
    """O pouco do BlueZ (o Bluetooth do Linux) de que precisamos, por D-Bus."""

    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        self.permitido = None       # só este aparelho pode parear connosco

    def chama(self, caminho, interface, metodo, args=None, espera=10):
        r = self.bus.call_sync(BLUEZ, caminho, interface, metodo, args, None,
                               Gio.DBusCallFlags.NONE, espera * 1000, None)
        return r.unpack()

    def objetos(self):
        return self.chama('/', 'org.freedesktop.DBus.ObjectManager',
                          'GetManagedObjects')[0]

    def adaptador(self):
        for caminho, faces in sorted(self.objetos().items()):
            if ADAPTADOR in faces:
                return caminho, faces[ADAPTADOR]
        raise Falha('Não encontrei Bluetooth neste PC.')

    def controles(self):
        return {c: f[APARELHO] for c, f in self.objetos().items()
                if APARELHO in f and e_controle(f[APARELHO])}

    def define(self, caminho, interface, nome, valor):
        self.chama(caminho, 'org.freedesktop.DBus.Properties', 'Set',
                   GLib.Variant('(ssv)', (interface, nome, valor)))

    def liga_bluetooth(self):
        caminho, p = self.adaptador()
        if p.get('Powered'):
            return False
        subprocess.run(['rfkill', 'unblock', 'bluetooth'], check=False,
                       stderr=subprocess.DEVNULL)
        for _ in range(10):
            try:
                self.define(caminho, ADAPTADOR, 'Powered', GLib.Variant('b', True))
            except GLib.Error:
                pass                # ainda a acordar
            if self.adaptador()[1].get('Powered'):
                return True
            time.sleep(0.5)
        raise Falha('Não consegui ligar o Bluetooth do PC.')

    def procura(self, sim):
        caminho, _ = self.adaptador()
        try:
            if sim:
                self.chama(caminho, ADAPTADOR, 'SetDiscoveryFilter', GLib.Variant(
                    '(a{sv})', ({'Transport': GLib.Variant('s', 'bredr')},)))
            self.chama(caminho, ADAPTADOR,
                       'StartDiscovery' if sim else 'StopDiscovery')
        except GLib.Error as e:
            if sim and 'InProgress' not in e.message:
                raise

    def esquece(self, aparelho):
        caminho, _ = self.adaptador()
        self.chama(caminho, ADAPTADOR, 'RemoveDevice',
                   GLib.Variant('(o)', (aparelho,)))

    def pareia(self, aparelho):
        self.permitido = aparelho
        try:
            self.chama(aparelho, APARELHO, 'Pair', espera=40)
        finally:
            self.permitido = None

    def confia(self, aparelho):
        self.define(aparelho, APARELHO, 'Trusted', GLib.Variant('b', True))

    def conecta(self, aparelho):
        self.chama(aparelho, APARELHO, 'Connect', espera=25)

    def desconecta(self, aparelho):
        self.chama(aparelho, APARELHO, 'Disconnect')

    # O agente responde às perguntas do pareamento. Só diz "sim" ao controle que
    # nós mesmos escolhemos; qualquer outro aparelho é recusado.
    XML = '''<node><interface name="org.bluez.Agent1">
      <method name="Release"/><method name="Cancel"/>
      <method name="RequestConfirmation"><arg type="o" direction="in"/>
        <arg type="u" direction="in"/></method>
      <method name="RequestAuthorization"><arg type="o" direction="in"/></method>
      <method name="AuthorizeService"><arg type="o" direction="in"/>
        <arg type="s" direction="in"/></method>
    </interface></node>'''

    def registra_agente(self):
        face = Gio.DBusNodeInfo.new_for_xml(self.XML).interfaces[0]
        self.bus.register_object(AGENTE, face, self._responde, None, None)
        try:
            self.chama('/org/bluez', 'org.bluez.AgentManager1', 'RegisterAgent',
                       GLib.Variant('(os)', (AGENTE, 'NoInputNoOutput')))
        except GLib.Error:
            pass                    # sem agente o BlueZ usa o modo simples

    def _responde(self, _bus, _quem, _cam, _face, metodo, args, pedido):
        args = args.unpack()
        if metodo in ('Release', 'Cancel') or (args and args[0] == self.permitido):
            pedido.return_value(None)
        else:
            pedido.return_dbus_error('org.bluez.Error.Rejected', 'Recusado')


# ---------------------------------------------------------------- o trabalho

class Conector:
    """Leva o controle de qualquer estado até "conectado do jeito certo"."""

    def __init__(self, bluez, diga, cabo=cabo_ligado, pronta=entrada_pronta,
                 dorme=time.sleep, agora=time.monotonic):
        self.bz, self.diga = bluez, diga
        self.cabo, self.pronta = cabo, pronta
        self.dorme, self.agora = dorme, agora
        self.parar = threading.Event()

    def pausa(self, s=0.5):
        if self.parar.is_set():
            raise Cancelado()
        self.dorme(s)

    def certo(self):
        """Controle com pareamento inteiro, conectado e com os botões prontos."""
        for p in self.bz.controles().values():
            if situacao(p) == CERTO and self.pronta(p['Address']):
                return p
        return None

    def firme(self, endereco):
        """O pareamento errado cai logo depois de ligar; este tem de durar."""
        for _ in range(6):
            p = self.certo()
            if not p or p['Address'] != endereco:
                return False
            self.pausa()
        return True

    def espera_certo(self, endereco, segundos):
        fim = self.agora() + segundos
        while self.agora() < fim:
            p = self.certo()
            if p and p['Address'] == endereco and self.firme(endereco):
                return p
            self.pausa()
        return None

    def conecta(self):
        self.diga('Ligando o Bluetooth do PC…')
        self.bz.liga_bluetooth()
        p = self.certo()
        if p and self.firme(p['Address']):
            return p

        if self.cabo():
            self.diga('Tire o cabo USB do controle. É com ele que o pareamento '
                      'costuma ficar pela metade.')
            while self.cabo():
                self.pausa()

        for n in range(TENTATIVAS):
            achado = self.espera_controle(n)
            if not isinstance(achado, str):
                return achado       # conectou sozinho com o botão PS
            p = self.refaz(achado)
            if p:
                return p
        raise Falha('O controle não completou o pareamento. Desligue-o segurando '
                    'PS por 10 segundos e tente outra vez.')

    def solta_errados(self):
        """Preso numa conexão pela metade, o controle não entra em pareamento."""
        for caminho, p in self.bz.controles().items():
            if situacao(p) == ERRADO:
                try:
                    self.bz.desconecta(caminho)
                except GLib.Error:
                    pass

    def espera_controle(self, n):
        """Espera o controle piscar (devolve o caminho) ou ligar bem sozinho."""
        self.diga(GESTO if n == 0 else 'Quase! Vamos de novo. ' + GESTO)
        self.bz.procura(True)
        try:
            fim = self.agora() + ESPERA
            while self.agora() < fim:
                p = self.certo()
                if p and self.firme(p['Address']):
                    return p
                self.solta_errados()
                # RSSI só existe se o controle respondeu à procura agora, ou
                # seja, se está mesmo em modo de pareamento.
                vistos = [(p['RSSI'], c) for c, p in self.bz.controles().items()
                          if 'RSSI' in p and not p.get('Connected')]
                if vistos:
                    return max(vistos)[1]       # o mais perto
                self.pausa()
        finally:
            self.bz.procura(False)
        raise Falha('Não encontrei o controle. Veja se ele tem bateria, se o PS4 '
                    'está desligado e tente outra vez.')

    def refaz(self, caminho):
        p = self.bz.controles().get(caminho)
        if not p:
            return None
        endereco = p['Address']
        # Registro antigo: a chave que ele guarda já não serve, porque o controle
        # está a criar uma nova. Apaga e procura o mesmo controle do zero.
        if p.get('Paired') or p.get('Trusted'):
            self.diga('Apagando o pareamento antigo…')
            self.bz.esquece(caminho)
            self.bz.procura(True)
            try:
                fim = self.agora() + 20
                while caminho not in self.bz.controles():
                    if self.agora() > fim:
                        return None
                    self.pausa()
            finally:
                self.bz.procura(False)

        self.diga('Controle encontrado! Pareando…')
        try:
            self.bz.pareia(caminho)
            self.bz.confia(caminho)
        except GLib.Error as e:
            print('pareamento:', e.message, file=sys.stderr)
            return None
        self.diga('Conectando…')
        try:
            self.bz.conecta(caminho)
        except GLib.Error as e:     # às vezes ele próprio já se ligou
            print('conexão:', e.message, file=sys.stderr)
        return self.espera_certo(endereco, 15)


def principal(controles):
    """O controle que interessa mostrar: conectado primeiro, depois pareado."""
    ordem = [CERTO, ERRADO, DESLIGADO, INCOMPLETO]
    guardados = [(c, p) for c, p in controles.items()
                 if p.get('Connected') or p.get('Paired') or p.get('Trusted')]
    return min(guardados, key=lambda x: ordem.index(situacao(x[1])),
               default=(None, None))


# ---------------------------------------------------------------- janela

def janela():
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk, Pango

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id='io.github.yberudev.ConectaControle')
            self.win = self.trabalho = self.caminho = None

        def do_activate(self):
            if self.win:
                self.win.present()
                return
            try:
                self.bz = Bluez()
                self.bz.registra_agente()
            except GLib.Error as e:
                print(e.message, file=sys.stderr)
            self.monta()
            self.atualiza()
            GLib.timeout_add(1500, self.atualiza)

        def monta(self):
            self.win = Gtk.ApplicationWindow(application=self, resizable=False,
                                             title='Conecta Controle')
            self.win.set_icon_name('input-gaming')
            self.win.set_position(Gtk.WindowPosition.CENTER)
            self.win.connect('destroy', lambda *_: self.cancela())
            cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                         margin=28)
            self.win.add(cx)
            icone = Gtk.Image.new_from_icon_name('input-gaming', Gtk.IconSize.DIALOG)
            icone.set_pixel_size(96)
            self.titulo = Gtk.Label()
            letra = Pango.AttrList()
            letra.insert(Pango.attr_scale_new(1.5))
            letra.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
            self.titulo.set_attributes(letra)
            self.texto = Gtk.Label(wrap=True, max_width_chars=40, width_chars=40,
                                   justify=Gtk.Justification.CENTER)
            self.texto.set_size_request(-1, 64)
            self.roda = Gtk.Spinner()
            self.roda.set_size_request(24, 24)
            self.botao = Gtk.Button(label='Conectar')
            self.botao.get_style_context().add_class('suggested-action')
            self.botao.connect('clicked', self.clique)
            self.desliga = Gtk.Button(label='Desligar controle')
            self.desliga.connect('clicked', self.desligar)
            self.desliga.set_no_show_all(True)
            for w in (icone, self.titulo, self.texto, self.roda, self.botao,
                      self.desliga):
                cx.pack_start(w, False, False, 0)
            self.win.show_all()
            self.botao.grab_focus()

        def mostra(self, titulo, texto):
            self.titulo.set_text(titulo)
            self.texto.set_text(texto)

        def atualiza(self):
            if not self.win or self.trabalho:
                return bool(self.win)
            try:
                ligado = self.bz.adaptador()[1].get('Powered')
                self.caminho, p = principal(self.bz.controles())
            except (GLib.Error, AttributeError):
                self.mostra('Sem Bluetooth', 'O serviço de Bluetooth do PC não '
                            'está a responder.')
                return True
            except Falha as e:
                self.mostra('Sem Bluetooth', str(e))
                return True
            s = situacao(p)
            if getattr(self, 'aviso', None) and s != CERTO:
                return True         # deixa o erro na tela até nova tentativa
            self.aviso = None
            titulo, texto = FRASES[s]
            if s == CERTO:
                b = bateria(p['Address'])
                if b is not None:
                    texto += f'\nBateria: {b}%'
            elif not ligado:
                texto = 'O Bluetooth está desligado. Clique em Conectar que eu ligo.'
            self.mostra(titulo, texto)
            self.botao.set_visible(s != CERTO)
            self.desliga.set_visible(s == CERTO)
            return True

        def clique(self, _):
            if self.trabalho:
                self.cancela()
                self.botao.set_sensitive(False)
                return
            self.aviso = None
            self.trabalho = Conector(self.bz, lambda t: GLib.idle_add(
                self.passo, t))
            self.botao.set_label('Cancelar')
            self.roda.start()
            threading.Thread(target=self.corre, args=(self.trabalho,),
                             daemon=True).start()

        def passo(self, t):
            if self.win and self.trabalho:
                self.mostra('Conectando o controle', t)

        def corre(self, trabalho):
            aviso = None
            try:
                trabalho.conecta()
            except Cancelado:
                pass
            except Falha as e:
                aviso = str(e)
            except Exception as e:
                print(repr(e), file=sys.stderr)
                aviso = 'O Bluetooth deu um erro. Tente outra vez.'
            GLib.idle_add(self.fim, aviso)

        def fim(self, aviso):
            self.trabalho = None
            if not self.win:
                return
            self.aviso = aviso
            self.roda.stop()
            self.botao.set_sensitive(True)
            self.botao.set_label('Tentar de novo' if aviso else 'Conectar')
            if aviso:
                self.mostra('Não deu certo', aviso)
            self.atualiza()

        def desligar(self, _):
            if self.caminho:
                try:
                    self.bz.desconecta(self.caminho)
                except GLib.Error as e:
                    print(e.message, file=sys.stderr)

        def cancela(self):
            if self.trabalho:
                self.trabalho.parar.set()

        def do_shutdown(self):
            self.win = None
            Gtk.Application.do_shutdown(self)

    return App().run([])


# ---------------------------------------------------------------- terminal

def estado(bz):
    p = principal(bz.controles())[1]
    s = situacao(p)
    print(*FRASES[s], sep='\n')
    return 0 if s == CERTO else 1


def terminal(bz):
    bz.registra_agente()
    c = Conector(bz, lambda t: print('•', t, flush=True))
    laco, saida = GLib.MainLoop(), [1]

    def corre():
        try:
            c.conecta()
            print('✔', *FRASES[CERTO])
            saida[0] = 0
        except Cancelado:
            print('Cancelado.')
        except Falha as e:
            print('✘', e)
        except GLib.Error as e:
            print('✘ O Bluetooth deu um erro:', e.message)
        finally:
            GLib.idle_add(laco.quit)

    t = threading.Thread(target=corre, daemon=True)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2,
                         lambda: c.parar.set() or True)
    t.start()
    laco.run()
    t.join(2)
    return saida[0]


def main(args):
    if not args:
        return janela()
    if args[0] in ('--terminal', '--estado') and len(args) == 1:
        try:
            return (terminal if args[0] == '--terminal' else estado)(Bluez())
        except GLib.Error as e:
            print('✘ O Bluetooth não respondeu:', e.message)
            return 1
    print(__doc__)
    return 0 if args[0] in ('-h', '--help') else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
