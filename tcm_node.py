import can
import cantools
import time
import csv

db = cantools.database.load_file('network_v1.dbc')
bus = can.interface.Bus(interface='udp_multicast', channel='224.0.0.1')

def carregar_perfil_marchas(arquivo):
    perfil = []
    try:
        with open(arquivo, 'r') as f:
            reader = csv.reader(f)
            next(reader)
            for row in reader:
                if row: perfil.append((float(row[0]), int(row[1])))
    except FileNotFoundError:
        perfil.append((0.0, 0))
    return perfil

def iniciar_tcm():
    print("TCM V2 Iniciado (Gear, Clutch, Temp).")
    perfil_marchas = carregar_perfil_marchas('marchas_profile.csv')
    start_time = time.time()
    
    trans_temp = 30.0 # Começa com o fluido a 30°C
    
    try:
        while True:
            tempo_decorrido = time.time() - start_time
            
            # 1. Lógica da Marcha
            marcha_atual = 0
            for t_mudanca, m_mudanca in perfil_marchas:
                if tempo_decorrido >= t_mudanca: marcha_atual = m_mudanca
                else: break
            
            # 2. Lógica da Embreagem (Se marcha > 0, embreagem acoplada)
            clutch = 1 if marcha_atual > 0 else 0
            
            # 3. Lógica Térmica (Esquenta 0.1°C por segundo até 85°C)
            if trans_temp < 85.0 and marcha_atual > 0:
                trans_temp += (0.1 * 0.2) # 0.2 é o cycle time
                
            data = db.get_message_by_name('GEARBOX_STATUS').encode({
                'Current_Gear': marcha_atual,
                'Clutch_Engaged': clutch,
                'Transmission_Temp': int(trans_temp)
            })
            
            msg = can.Message(arbitration_id=0x100, data=data, is_extended_id=False)
            bus.send(msg)
            
            # LOG RESTAURADO: Visualização da Mensagem M1 no Terminal
            print(f"[{tempo_decorrido:.1f}s] TCM Tx M1 -> Marcha: {marcha_atual} | Embr: {clutch} | Temp: {int(trans_temp)}°C")
            
            time.sleep(0.2)
            
    except KeyboardInterrupt: pass
    finally: bus.shutdown()

if __name__ == "__main__":
    iniciar_tcm()