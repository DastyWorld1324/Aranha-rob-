import math

# ================================================================
# MEDIDAS DO ROBÔ (em cm)
# Quando o robô mudar, é só mudar os números aqui.
# ================================================================
braco1 = 5.6          # o braço 2 precisa ser maior que o braço 1
braco2 = 7.8
BaseAltura = 4        # altura do eixo do ombro em relação ao chão

# Tamanho do corpo (só serve para desenhar na página)
CorpoLargura = 10
CorpoComprimento = 16

# Onde fica a coxa de cada pata no corpo (só serve para desenhar na página).
# (X, Y) medidos a partir do centro do corpo: X para a direita, Y para a frente.
PosicaoDaCoxa = {
    1: (-5, 8),       # frente esquerda
    2: (5, 8),        # frente direita
    3: (5, -8),       # trás direita
    4: (-5, -8),      # trás esquerda
}


# ================================================================
# LADO DA PATA
# +1 = pata com motores da direita
# -1 = pata com motores espelhados (esquerda)
#  0 = número de pata que não existe
# ================================================================
def lado_da_pata(Pata):
    if Pata == 1:
        ValorAjuste = -1
    elif Pata == 2:
        ValorAjuste = 1
    elif Pata == 3:
        ValorAjuste = 1
    elif Pata == 4:
        ValorAjuste = -1
    else:
        ValorAjuste = 0
    return ValorAjuste


# ================================================================
# CÁLCULO DOS ÂNGULOS
# Recebe o alvo (x, y, z) medido a partir do eixo da coxa dessa pata.
# Devolve um dicionário. Se deu certo, 'ok' vale True e ele traz os ângulos.
# Se não deu, 'ok' vale False e ele traz a mensagem em 'erro'.
# ================================================================
def calcular_pata(x, y, z, Pata):
    ValorAjuste = lado_da_pata(Pata)

    if ValorAjuste == 0:
        return {'ok': False, 'erro': 'O valor não corresponde a nenhuma pata'}

    if z < 0:
        return {'ok': False, 'erro': 'Z não pode ser negativo'}

    # Distância no chão (vista de cima) e altura em relação ao eixo do ombro
    R = math.sqrt(x * x + y * y)
    altura = z - BaseAltura

    # Distância em linha reta do eixo do ombro até o alvo
    hipotenusa = math.sqrt(R * R + altura * altura)

    if hipotenusa > braco1 + braco2 or hipotenusa < braco2 - braco1:
        return {'ok': False, 'erro': 'O alvo está fora do alcance do braço'}

    # Na pata espelhada o X "para fora" é negativo, então invertemos o sinal
    xLocal = x * ValorAjuste

    # Giro da base, visto de cima
    angMotorCoxa = 90 + ValorAjuste * math.degrees(math.atan2(y, xLocal))

    # Lei dos cossenos: os 3 lados do triângulo são braco1, braco2 e hipotenusa.
    # Os cossenos são limitados a [-1, 1] para evitar erro de ponto flutuante
    # no limite exato do alcance (evita ValueError no acos).
    def limitar(c):
        return max(-1.0, min(1.0, c))

    cosA = limitar((braco1 * braco1 + hipotenusa * hipotenusa - braco2 * braco2) / (2 * braco1 * hipotenusa))
    cosB = limitar((braco1 * braco1 + braco2 * braco2 - hipotenusa * hipotenusa) / (2 * braco1 * braco2))
    cosC = limitar((braco2 * braco2 + hipotenusa * hipotenusa - braco1 * braco1) / (2 * braco2 * hipotenusa))

    # acos devolve radianos, degrees converte para graus
    angA = math.degrees(math.acos(cosA))
    angB = math.degrees(math.acos(cosB))
    angC = math.degrees(math.acos(cosC))

    # Pernas e joelhos: as patas da frente (1 e 2) têm a convenção do servo
    # invertida em relação às de trás (3 e 4). A coxa não muda.
    if Pata == 1 or Pata == 2:
        SinalPernaJoelho = -ValorAjuste
    else:
        SinalPernaJoelho = ValorAjuste

    # Inclinação da linha até o alvo (vista de lado), mais o ângulo A
    angMotorPerna = math.degrees(math.atan2(altura, R)) + angA
    angMotorPerna = 90 + SinalPernaJoelho * angMotorPerna

    # Joelho: esticado em 0° nas patas 1 e 3, e em 180° nas patas 2 e 4
    if SinalPernaJoelho == 1:
        angMotorJoelho = 180 - angB
    else:
        angMotorJoelho = angB

    if angMotorPerna < 0 or angMotorPerna > 180:
        return {'ok': False, 'erro': 'Alvo fora de alcance para o motor da perna'}

    if angMotorJoelho < 0 or angMotorJoelho > 180:
        return {'ok': False, 'erro': 'Alvo fora de alcance para o motor do joelho'}

    if angMotorCoxa < 0 or angMotorCoxa > 180:
        return {'ok': False, 'erro': 'Alvo fora de alcance para o motor da coxa'}

    return {
        'ok': True,
        'lado': ValorAjuste,
        'coxa': angMotorCoxa,
        'perna': angMotorPerna,
        'joelho': angMotorJoelho,
        'A': angA,
        'B': angB,
        'C': angC,
    }