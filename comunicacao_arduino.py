import time

# A biblioteca pyserial é quem fala com a porta USB.
# Para instalar, no terminal:   pip install pyserial
# Se ela não estiver instalada, o servidor continua funcionando em modo simulação.
try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

# Precisa ser igual ao Serial.begin() do aranha.ino
VELOCIDADE = 115200

# Guarda a conexão com o Arduino. 'porta' fica None enquanto não houver aranha ligada.
conexao = {'porta': None, 'nome': ''}


# ================================================================
# Mostra no terminal as portas USB que o computador está vendo.
# Serve para descobrir qual é a porta do Arduino.
# ================================================================
def listar_portas():
    if serial is None:
        return

    portas = serial.tools.list_ports.comports()
    if len(portas) == 0:
        print('Nenhuma porta USB encontrada. O Arduino está plugado?')
        return

    print('Portas encontradas:')
    for porta in portas:
        print('  ' + porta.device + '  -  ' + porta.description)


# ================================================================
# Abre a conexão com o Arduino. Devolve True se deu certo.
# ================================================================
def conectar(nome_da_porta):
    if serial is None:
        print('Aviso: a biblioteca pyserial não está instalada (pip install pyserial).')
        return False

    try:
        porta = serial.Serial(nome_da_porta, VELOCIDADE, timeout=0.5)
    except serial.SerialException as erro:
        print('Aviso: não consegui abrir a porta ' + nome_da_porta + ': ' + str(erro))
        listar_portas()
        return False

    # O Arduino reinicia quando a porta abre. Espera ele ficar pronto.
    time.sleep(2)

    conexao['porta'] = porta
    conexao['nome'] = nome_da_porta
    ler_mensagens()
    return True


def esta_conectada():
    return conexao['porta'] is not None


# ================================================================
# Mostra no terminal o que o Arduino escreveu (por exemplo "ARANHA PRONTA")
# ================================================================
def ler_mensagens():
    porta = conexao['porta']
    if porta is None:
        return

    while porta.in_waiting > 0:
        linha = porta.readline().decode('ascii', errors='ignore').strip()
        if linha != '':
            print('Aranha: ' + linha)


# ================================================================
# Manda uma linha de texto para o Arduino. Devolve True se deu certo.
# ================================================================
def enviar(texto):
    porta = conexao['porta']
    if porta is None:
        return False

    try:
        porta.write((texto + '\n').encode('ascii'))
        porta.flush()
        ler_mensagens()
    except (serial.SerialException, OSError):
        print('Aviso: perdi a conexão com a aranha.')
        conexao['porta'] = None
        conexao['nome'] = ''
        return False

    return True


# ================================================================
# Os dois comandos que o Arduino entende
# ================================================================

# Move os 3 motores de uma pata.   Exemplo de linha enviada: P2,135.00,164.81,79.31
def mover_pata(Pata, coxa, perna, joelho):
    return enviar(f'P{Pata},{coxa:.2f},{perna:.2f},{joelho:.2f}')


# Leva todos os servos para 90°
def centralizar():
    return enviar('C')