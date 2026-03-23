# Makefile para iniciar todos os nós de uma vez

.PHONY: all start stop

all: start

start:
	@echo "Inicializando ECM, ICM e TCM em background..."
	python3 ecm_node.py &
	python3 tcm_node.py &
	@echo "ECM, ICM e TCM iniciados."
	@echo "Use 'make stop' para encerrar os processos."

stop:
	@echo "Finalizando ECM, ICM e TCM..."
	pkill -f ecm_node.py || true
	pkill -f tcm_node.py || true
	@echo "Pronto."
