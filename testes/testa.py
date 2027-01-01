"""Testa o caminho todo com um Bluetooth de mentira: python3 testes/testa.py"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import conecta_controle as cc

C, MAC = '/dev1', 'AA:BB:CC:DD:EE:FF'


class Falso:
    """pisca: está em modo de pareamento. meia: quantos pareamentos saem errados."""

    def __init__(self, pisca=True, meia=0, **p):
        self.devs, self.log = {}, []
        self.pisca, self.meia, self.buscando = pisca, meia, False
        if p:
            self.devs[C] = self.novo(**p)

    def novo(self, **p):
        return {'Address': MAC, 'Class': 0x2508, 'Paired': False, 'Bonded': False,
                'Trusted': False, 'Connected': False, **p}

    def controles(self):
        if self.buscando and self.pisca:
            self.devs.setdefault(C, self.novo())['RSSI'] = -50
        return {c: dict(p) for c, p in self.devs.items()}

    def liga_bluetooth(self): self.log.append('liga')
    def procura(self, sim):
        self.buscando = sim
        if not sim:
            for p in self.devs.values():
                p.pop('RSSI', None)
    def esquece(self, c): self.log.append('esquece'); del self.devs[c]
    def pareia(self, c):
        self.log.append('pareia')
        ok = self.meia <= 0
        self.meia -= 1
        self.devs[c].update(Paired=ok, Bonded=ok)
    def confia(self, c): self.devs[c]['Trusted'] = True
    def conecta(self, c): self.log.append('conecta'); self.devs[c]['Connected'] = True
    def desconecta(self, c): self.log.append('solta'); self.devs[c]['Connected'] = False


class Testes(unittest.TestCase):
    def roda(self, bz, cabo=lambda: False):
        self.t, self.falas = 0, []
        def dorme(s): self.t += s
        self.c = cc.Conector(bz, self.falas.append, cabo, lambda e: True, dorme,
                             lambda: self.t)
        return self.c.conecta()

    def certo(self, bz):
        self.assertEqual(cc.situacao(bz.devs[C]), cc.CERTO)
        self.assertTrue(bz.devs[C]['Trusted'] or 'pareia' not in bz.log)

    def test_controle_novo(self):
        bz = Falso(); self.roda(bz); self.certo(bz)
        self.assertNotIn('esquece', bz.log)

    def test_incompleto_depois_do_ps4(self):
        bz = Falso(Trusted=True); self.roda(bz); self.certo(bz)
        self.assertEqual(bz.log, ['liga', 'esquece', 'pareia', 'conecta'])

    def test_conectado_errado(self):
        bz = Falso(Trusted=True, Connected=True); self.roda(bz); self.certo(bz)
        self.assertEqual(bz.log[1:3], ['solta', 'esquece'])

    def test_chave_velha(self):
        bz = Falso(Paired=True, Bonded=True, Trusted=True)
        self.roda(bz); self.certo(bz); self.assertIn('esquece', bz.log)

    def test_ja_certo_nao_mexe(self):
        bz = Falso(Paired=True, Bonded=True, Connected=True)
        self.roda(bz); self.assertEqual(bz.log, ['liga'])

    def test_nao_apaga_sem_ver_o_controle(self):
        bz = Falso(pisca=False, Paired=True, Bonded=True, Trusted=True)
        with self.assertRaises(cc.Falha): self.roda(bz)
        self.assertEqual(bz.log, ['liga']); self.assertFalse(bz.buscando)

    def test_segunda_tentativa(self):
        bz = Falso(meia=1)
        # a 1a tentativa fica conectada pela metade: o programa tem de a soltar
        self.roda(bz); self.certo(bz); self.assertEqual(bz.log.count('pareia'), 2)

    def test_espera_tirar_cabo(self):
        vezes = iter([True, True, True, False])
        bz = Falso(); self.roda(bz, lambda: next(vezes)); self.certo(bz)
        self.assertTrue(any('cabo' in f for f in self.falas))

    def test_cancelar(self):
        bz = Falso(pisca=False)
        c = cc.Conector(bz, lambda t: None, lambda: False, lambda e: True,
                        lambda s: c.parar.set())
        with self.assertRaises(cc.Cancelado): c.conecta()
        self.assertFalse(bz.buscando)

    def test_so_controles(self):
        self.assertTrue(cc.e_controle({'Class': 0x2508}))
        self.assertFalse(cc.e_controle({'Class': 0x5a020c, 'Icon': 'phone'}))
        self.assertFalse(cc.e_controle({'Class': 0x2540}))   # teclado


if __name__ == '__main__':
    unittest.main()
