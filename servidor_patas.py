import json
import math
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

import calculo_patas
import comunicacao_arduino

# Onde o servidor fica disponível:
#   '127.0.0.1' = só neste computador
#   '0.0.0.0'   = qualquer aparelho da sua rede consegue abrir a página
ENDERECO = '127.0.0.1'
PORTA = 8000

# A porta USB do Arduino. Exemplos:
#   'COM3'            (Windows)
#   '/dev/ttyUSB0'    (Linux)
#   '/dev/ttyACM0'    (Linux, alguns Arduinos)
# Deixe None para usar só a simulação, sem a aranha.
# Se não souber qual é, deixe None: o servidor mostra as portas que encontrou.
PORTA_SERIAL = '/dev/ttyACM0'

# A pasta onde estão os arquivos da página
PASTA = os.path.dirname(os.path.abspath(__file__))

# A página inteira (visual, botões e lógica) está no arquivo index.html
ARQUIVO_DA_PAGINA = 'index.html'

# Limites de ângulo dos servos. O firmware já limita em 5–175, mas a página
# precisa saber a faixa para desenhar os sliders do controle manual.
# Se quiser permitir 0–180 na página (e deixar o firmware cortar em 5–175),
# deixe 0 e 180. Se quiser que a página já mostre a faixa segura, use 5 e 175.
ANGULO_MINIMO = 0
ANGULO_MAXIMO = 180


# ================================================================
# As medidas do robô, que a página usa para desenhar (rota /config)
# ================================================================
def montar_config():
    lista_de_patas = []
    for numero in calculo_patas.PosicaoDaCoxa:
        coxaX, coxaY = calculo_patas.PosicaoDaCoxa[numero]
        lista_de_patas.append({
            'numero': numero,
            'coxaX': coxaX,
            'coxaY': coxaY,
            'lado': calculo_patas.lado_da_pata(numero),
        })

    return {
        'braco1': calculo_patas.braco1,
        'braco2': calculo_patas.braco2,
        'baseAltura': calculo_patas.BaseAltura,
        'corpoLargura': calculo_patas.CorpoLargura,
        'corpoComprimento': calculo_patas.CorpoComprimento,
        'anguloMinimo': ANGULO_MINIMO,
        'anguloMaximo': ANGULO_MAXIMO,
        'patas': lista_de_patas,
    }


# ================================================================
# Converte pata, x, y e z para números e recusa valores estranhos.
# Se algo estiver errado, dá erro (ValueError, TypeError ou KeyError).
# ================================================================
def validar_alvo(pata, x, y, z):
    Pata = int(pata)

    # O robô tem 4 patas, numeradas de 1 a 4
    if Pata < 1 or Pata > 4:
        raise ValueError('pata precisa ser 1, 2, 3 ou 4')

    x = float(x)
    y = float(y)
    z = float(z)

    # Recusa valores como "nan" e "infinity", que não são números de verdade
    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
        raise ValueError('x, y e z precisam ser números válidos')

    return Pata, x, y, z


# ================================================================
# Converte pata e os três ângulos para números e recusa valores estranhos.
# ================================================================
def validar_angulos(pata, coxa, perna, joelho):
    Pata = int(pata)

    if Pata < 1 or Pata > 4:
        raise ValueError('pata precisa ser 1, 2, 3 ou 4')

    coxa = float(coxa)
    perna = float(perna)
    joelho = float(joelho)

    if not (math.isfinite(coxa) and math.isfinite(perna) and math.isfinite(joelho)):
        raise ValueError('ângulos precisam ser números válidos')

    return Pata, coxa, perna, joelho


# ================================================================
# O servidor. Ele atende estes pedidos:
#
#   GET  /                         -> entrega a página (index.html)
#   GET  /config                   -> devolve as medidas do robô
#   GET  /aranha                   -> diz se a aranha está conectada
#   GET  /api?pata=1&x=6&y=6&z=6   -> só CALCULA os ângulos (não mexe na aranha)
#
#   POST /mover                    -> calcula os ângulos E manda para a aranha
#   POST /angulo                   -> manda ângulos diretos (controle manual)
#   POST /centralizar              -> leva todos os servos para 90°
#
# Os pedidos que mexem na aranha são POST de propósito: assim, nenhum
# outro site aberto no navegador consegue mexer nela só com um link.
# ================================================================
class Servidor(BaseHTTPRequestHandler):

    def responder(self, codigo, tipo, conteudo):
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(conteudo)))
        # Faz o navegador sempre buscar a versão mais nova quando você editar os arquivos
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(conteudo)

    def responder_json(self, codigo, dados):
        texto = json.dumps(dados)
        self.responder(codigo, 'application/json; charset=utf-8', texto.encode('utf-8'))

    # ------------------------------------------------------------
    # Pedidos GET (só leitura: nunca mexem na aranha)
    # ------------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        rota = url.path

        if rota == '/':
            with open(os.path.join(PASTA, ARQUIVO_DA_PAGINA), 'rb') as arquivo:
                self.responder(200, 'text/html; charset=utf-8', arquivo.read())

        elif rota == '/config':
            self.responder_json(200, montar_config())

        elif rota == '/aranha':
            self.responder_json(200, {
                'conectada': comunicacao_arduino.esta_conectada(),
                'porta': comunicacao_arduino.conexao['nome'],
            })

        elif rota == '/api':
            self.calcular_sem_mover(url.query)

        else:
            self.responder(404, 'text/plain; charset=utf-8', 'Página não encontrada'.encode('utf-8'))

    def calcular_sem_mover(self, texto_do_endereco):
        dados = parse_qs(texto_do_endereco)

        try:
            Pata, x, y, z = validar_alvo(dados['pata'][0], dados['x'][0], dados['y'][0], dados['z'][0])
        except (KeyError, ValueError, TypeError):
            self.responder_json(400, {'ok': False, 'erro': 'Envie pata, x, y e z como números'})
            return

        self.responder_json(200, calculo_patas.calcular_pata(x, y, z, Pata))

    # ------------------------------------------------------------
    # Pedidos POST (os que mexem na aranha)
    # ------------------------------------------------------------
    def do_POST(self):
        if not self.pedido_vem_da_nossa_pagina():
            self.responder_json(403, {'ok': False, 'erro': 'Pedido recusado'})
            return

        rota = urlparse(self.path).path

        if rota == '/mover':
            self.calcular_e_mover()

        elif rota == '/angulo':
            self.mover_angulo_direto()

        elif rota == '/centralizar':
            enviado = comunicacao_arduino.centralizar()
            self.responder_json(200, {'enviado': enviado})

        else:
            self.responder(404, 'text/plain; charset=utf-8', 'Página não encontrada'.encode('utf-8'))

    def calcular_e_mover(self):
        try:
            tamanho = int(self.headers.get('Content-Length', 0))
            if tamanho > 1000:
                raise ValueError('pedido grande demais')
            dados = json.loads(self.rfile.read(tamanho))
            Pata, x, y, z = validar_alvo(dados['pata'], dados['x'], dados['y'], dados['z'])
        except (KeyError, ValueError, TypeError):
            self.responder_json(400, {'ok': False, 'erro': 'Envie pata, x, y e z como números'})
            return

        resultado = calculo_patas.calcular_pata(x, y, z, Pata)

        # Só manda para a aranha se o cálculo deu certo
        resultado['enviado'] = False
        if resultado['ok']:
            resultado['enviado'] = comunicacao_arduino.mover_pata(
                Pata, resultado['coxa'], resultado['perna'], resultado['joelho'])

        self.responder_json(200, resultado)

    # ------------------------------------------------------------
    # Move uma pata direto para os ângulos dados, sem passar pela
    # cinemática. Usado pelo controle manual de cada servo.
    # ------------------------------------------------------------
    def mover_angulo_direto(self):
        try:
            tamanho = int(self.headers.get('Content-Length', 0))
            if tamanho > 1000:
                raise ValueError('pedido grande demais')
            dados = json.loads(self.rfile.read(tamanho))
            Pata, coxa, perna, joelho = validar_angulos(
                dados['pata'], dados['coxa'], dados['perna'], dados['joelho'])
        except (KeyError, ValueError, TypeError):
            self.responder_json(400, {'ok': False, 'erro': 'Envie pata, coxa, perna e joelho como números'})
            return

        # Limita à faixa segura antes de mandar (o firmware também limita em 5–175)
        coxa = max(ANGULO_MINIMO, min(ANGULO_MAXIMO, coxa))
        perna = max(ANGULO_MINIMO, min(ANGULO_MAXIMO, perna))
        joelho = max(ANGULO_MINIMO, min(ANGULO_MAXIMO, joelho))

        enviado = comunicacao_arduino.mover_pata(Pata, coxa, perna, joelho)

        self.responder_json(200, {
            'ok': True,
            'lado': calculo_patas.lado_da_pata(Pata),
            'coxa': coxa,
            'perna': perna,
            'joelho': joelho,
            'enviado': enviado,
        })

    # Confere se o pedido veio da nossa própria página e não de outro site
    def pedido_vem_da_nossa_pagina(self):
        host = self.headers.get('Host', '')
        origem = self.headers.get('Origin', '')

        # No modo "só neste computador", o endereço precisa ser localhost
        if ENDERECO == '127.0.0.1':
            aceitos = ['localhost:' + str(PORTA), '127.0.0.1:' + str(PORTA)]
            if host not in aceitos:
                return False

        # Se o navegador não mandou Origin (alguns casos de same-origin),
        # confia no Host local já validado acima.
        if origem == '':
            return True

        return origem == 'http://' + host

    def log_message(self, formato, *argumentos):
        pass    # não escreve uma linha no terminal a cada movimento do controle


# ================================================================
# Liga a conexão com a aranha (se estiver configurada) e o servidor
# ================================================================
if PORTA_SERIAL is None:
    print('Modo simulação: nenhuma aranha configurada (veja PORTA_SERIAL no topo deste arquivo).')
    comunicacao_arduino.listar_portas()
else:
    if comunicacao_arduino.conectar(PORTA_SERIAL):
        print('Aranha conectada em ' + PORTA_SERIAL)
    else:
        print('Seguindo em modo simulação.')

servidor = HTTPServer((ENDERECO, PORTA), Servidor)
print('Servidor no ar: http://localhost:' + str(PORTA))
print('Para parar, aperte Ctrl + C')

try:
    servidor.serve_forever()
except KeyboardInterrupt:
    print('Servidor encerrado')
    servidor.server_close()