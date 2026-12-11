// ================================================================
// ARANHA ROBÔ - código do Arduino
//
// Recebe os ângulos dos servos pela USB (enviados pelo servidor em
// Python) e move os 12 servos (4 patas x 3 motores) de forma suave.
//
// Comandos que o Arduino entende (uma linha de texto para cada):
//   P<pata>,<coxa>,<perna>,<joelho>     exemplo: P2,135.00,164.81,79.31
//   C                                   leva todos os servos para 90°
//
// IMPORTANTE (ligações):
//   - Os servos NÃO podem ser alimentados pelo pino 5V do Arduino.
//     Use uma fonte externa (5V a 6V, com corrente suficiente para 12 servos).
//   - O GND da fonte precisa estar ligado ao GND do Arduino.
// ================================================================

#include <Servo.h>
#include <math.h>       // para round() e isnan()


// ----------------------------------------------------------------
// CONFIGURAÇÕES (é aqui que você mexe)
// ----------------------------------------------------------------

constexpr int NUMERO_DE_PATAS = 4;
constexpr int MOTORES_POR_PATA = 3;

// Pino de cada servo. Cada linha é uma pata: {coxa, perna, joelho}
// Evite os pinos 0 e 1, que são usados pela comunicação USB.
const int PINOS[NUMERO_DE_PATAS][MOTORES_POR_PATA] = {
  {3, 2, 13},       // pata 1
  {6, 5, 4},        // pata 2
  {9, 8, 7},        // pata 3
  {12, 11, 10}      // pata 4
};

// Ajuste fino de cada servo, em graus. Serve para corrigir um servo que
// ficou um pouco torto na montagem (some ou subtraia alguns graus).
const int AJUSTE[NUMERO_DE_PATAS][MOTORES_POR_PATA] = {
  {0, 0, 0},        // pata 1
  {0, 0, 0},        // pata 2
  {0, 0, 0},        // pata 3
  {0, 0, 0}         // pata 4
};

// Limites de segurança: o servo nunca vai além desses ângulos.
// Deixar uma folga das pontas (0 e 180) evita que o servo force contra o batente.
const int ANGULO_MINIMO = 5;
const int ANGULO_MAXIMO = 175;

// Velocidade dos movimentos: a cada passo o servo anda no máximo isto (em graus).
// Maior = mais rápido. Menor = mais suave.
const float VELOCIDADE = 2.0;

// Tempo entre um passo e outro (em milissegundos)
const int INTERVALO_DO_PASSO = 15;

// Tamanho máximo de uma linha de comando (proteção contra lixo na serial)
const int TAMANHO_MAXIMO_DA_LINHA = 64;

// Velocidade da comunicação USB. Precisa ser igual à do Python.
const long VELOCIDADE_SERIAL = 115200;


// ----------------------------------------------------------------
// VARIÁVEIS
// ----------------------------------------------------------------

Servo servos[NUMERO_DE_PATAS][MOTORES_POR_PATA];   // os 12 servos

float anguloAtual[NUMERO_DE_PATAS][MOTORES_POR_PATA];  // onde cada servo está agora
float anguloAlvo[NUMERO_DE_PATAS][MOTORES_POR_PATA];   // para onde cada servo deve ir

unsigned long horaDoUltimoPasso = 0;
String linhaRecebida = "";       // acumula os caracteres até chegar o '\n'


// ----------------------------------------------------------------
// Converte o ângulo calculado no ângulo que vai de fato para o servo
// (aplica o ajuste fino e os limites de segurança)
// ----------------------------------------------------------------
int posicaoDoServo(int pata, int motor) {
  int angulo = round(anguloAtual[pata][motor]) + AJUSTE[pata][motor];
  return constrain(angulo, ANGULO_MINIMO, ANGULO_MAXIMO);
}


// ----------------------------------------------------------------
// Define para onde os 3 motores de uma pata devem ir
// ----------------------------------------------------------------
void definirAlvo(int pata, float coxa, float perna, float joelho) {
  if (pata < 1 || pata > NUMERO_DE_PATAS) {
    Serial.println("ERRO pata invalida");
    return;
  }

  // Valores inválidos (NaN) podem vir de um comando malformado.
  // constrain() não trata NaN de forma confiável, então barramos aqui.
  if (isnan(coxa) || isnan(perna) || isnan(joelho)) {
    Serial.println("ERRO valor invalido");
    return;
  }

  int i = pata - 1;       // a pata 1 fica na posição 0 das listas
  anguloAlvo[i][0] = constrain(coxa, 0.0, 180.0);
  anguloAlvo[i][1] = constrain(perna, 0.0, 180.0);
  anguloAlvo[i][2] = constrain(joelho, 0.0, 180.0);
}


// ----------------------------------------------------------------
// Manda todos os servos para 90° (útil para montar e calibrar)
// ----------------------------------------------------------------
void centralizarTudo() {
  for (int p = 0; p < NUMERO_DE_PATAS; p++) {
    for (int m = 0; m < MOTORES_POR_PATA; m++) {
      anguloAlvo[p][m] = 90;
    }
  }
  Serial.println("CENTRALIZADO");
}


// ----------------------------------------------------------------
// Processa uma linha já completa (sem o '\n' e sem espaços nas pontas)
// ----------------------------------------------------------------
void processarLinha(String linha) {
  linha.trim();
  if (linha.length() == 0) return;

  if (linha[0] == 'C') {
    centralizarTudo();
    return;
  }

  if (linha[0] == 'P') {
    // Remove o 'P' do início da string
    linha.remove(0, 1); 
    
    // Encontra as posições das vírgulas
    int v1 = linha.indexOf(',');
    int v2 = linha.indexOf(',', v1 + 1);
    int v3 = linha.indexOf(',', v2 + 1);

    // Se encontrou as 3 vírgulas, extrai os pedaços e converte
    if (v1 > 0 && v2 > 0 && v3 > 0) {
      int pata = linha.substring(0, v1).toInt();
      float coxa = linha.substring(v1 + 1, v2).toFloat();
      float perna = linha.substring(v2 + 1, v3).toFloat();
      float joelho = linha.substring(v3 + 1).toFloat();

      definirAlvo(pata, coxa, perna, joelho);
    } else {
      Serial.println("ERRO: formato invalido (faltam virgulas)");
    }
    return;
  }

  // Comando desconhecido: ignora silenciosamente
}


// ----------------------------------------------------------------
// Lê o que chegou pela USB sem bloquear o resto do programa.
// Vai acumulando caracteres até encontrar o '\n' e então processa.
// ----------------------------------------------------------------
void lerComando() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      linhaRecebida.trim();              // remove '\r' e espaços
      processarLinha(linhaRecebida);
      linhaRecebida = "";
    } else if (linhaRecebida.length() < TAMANHO_MAXIMO_DA_LINHA) {
      linhaRecebida += c;
    } else {
      // Linha grande demais: descarta para não estourar a memória
      linhaRecebida = "";
    }
  }
}


// ----------------------------------------------------------------
// Anda um pequeno passo em direção ao alvo, em todos os servos.
// É isso que deixa o movimento suave, em vez de um pulo brusco.
// ----------------------------------------------------------------
void moverServos() {
  unsigned long agora = millis();
  if (agora - horaDoUltimoPasso < INTERVALO_DO_PASSO) {
    return;       // ainda não é hora do próximo passo
  }
  horaDoUltimoPasso = agora;

  for (int p = 0; p < NUMERO_DE_PATAS; p++) {
    for (int m = 0; m < MOTORES_POR_PATA; m++) {
      float diferenca = anguloAlvo[p][m] - anguloAtual[p][m];

      if (diferenca > VELOCIDADE) {
        anguloAtual[p][m] += VELOCIDADE;
      } else if (diferenca < -VELOCIDADE) {
        anguloAtual[p][m] -= VELOCIDADE;
      } else {
        anguloAtual[p][m] = anguloAlvo[p][m];
      }

      servos[p][m].write(posicaoDoServo(p, m));
    }
  }
}


// ----------------------------------------------------------------
// setup: roda uma vez quando o Arduino liga
// ----------------------------------------------------------------
void setup() {
  Serial.begin(VELOCIDADE_SERIAL);

  // Começa com todos os servos em 90°
  for (int p = 0; p < NUMERO_DE_PATAS; p++) {
    for (int m = 0; m < MOTORES_POR_PATA; m++) {
      anguloAtual[p][m] = 90;
      anguloAlvo[p][m] = 90;
      servos[p][m].attach(PINOS[p][m]);
      servos[p][m].write(posicaoDoServo(p, m));
    }
  }

  Serial.println("ARANHA PRONTA");
}


// ----------------------------------------------------------------
// loop: roda sem parar
// ----------------------------------------------------------------
void loop() {
  lerComando();
  moverServos();
}