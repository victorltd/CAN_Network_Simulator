import can
import cantools
import time
import csv

# 1. Carrega o contrato da rede
db = cantools.database.load_file('network_v1.dbc')

# 2. Conecta ao barramento virtual UDP
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

def carregar_perfil_marchas(arquivo):
    """Le o arquivo CSV e retorna uma lista de tuplas (tempo, marcha)."""
    perfil = []
    try:
        with open(arquivo, 'r') as f:
            reader = csv.reader(f)
            next(reader)  # Pular o cabecalho
            for row in reader:
                if row:
                    perfil.append((float(row[0]), int(row[1])))
    except FileNotFoundError:
        print(f"Aviso: Arquivo {arquivo} nao encontrado. Iniciando em Neutro (0).")
        perfil.append((0.0, 0))
    return perfil

def obter_marcha_atual(perfil, tempo_decorrido):
    """Compara o tempo atual com o perfil do CSV para definir a marcha."""
    marcha = 0  # Neutro por padrao
    for tempo_mudanca, marcha_mudanca in perfil:
        if tempo_decorrido >= tempo_mudanca:
            marcha = marcha_mudanca
        else:
            break  # Como o CSV e cronologico, podemos interromper a busca
    return marcha

def iniciar_tcm():
    print("TCM (Transmission Control Module) Iniciado.")
    print("Transmitindo M1 (GEARBOX_STATUS) a 5Hz (200ms)...")
    
    perfil_marchas = carregar_perfil_marchas('marchas_profile.csv')
    start_time = time.time()
    
    try:
        while True:
            # Controle de tempo da simulacao
            tempo_decorrido = time.time() - start_time
            
            # Logica de negocio: Qual a marcha agora?
            marcha_atual = obter_marcha_atual(perfil_marchas, tempo_decorrido)
            
            # Encapsulamento de Dados (Camada de Apresentacao/Sessao)
            data = db.get_message_by_name('GEARBOX_STATUS').encode({
                'Current_Gear': marcha_atual
            })
            
            # Montagem do Frame CAN (Camada de Enlace)
            msg = can.Message(arbitration_id=0x100, data=data, is_extended_id=False)
            
            # Transmissao (Camada Fisica Virtual)
            bus.send(msg)
            
            # Saida no terminal apenas para debug visual
            print(f"[{tempo_decorrido:.1f}s] TCM Tx -> Marcha: {marcha_atual}")
            
            # Restricao de tempo de ciclo estrito (200ms)
            time.sleep(0.2)
            
    except KeyboardInterrupt:
        print("\nTCM Desligado pelo usuario.")
    finally:
        bus.shutdown()

if __name__ == "__main__":
    iniciar_tcm()