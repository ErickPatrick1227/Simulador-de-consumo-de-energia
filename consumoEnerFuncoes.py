import matplotlib.pyplot as plt

# 🔹 Função: Tratar Potência
def tratar_potencia(pot_raw):
    """Converte entrada de potência (em W ou kW) para kW, validando limites."""
    pot_raw = str(pot_raw).strip().lower()

    if pot_raw.endswith("kw"):
        potencia = float(pot_raw[:-2])
    elif pot_raw.endswith("w"):
        potencia = float(pot_raw[:-1]) / 1000
    else:
        valor = float(pot_raw)
        # se o número for > 1, assume W; caso contrário, kW
        potencia = valor / 1000 if valor > 1 else valor

    if potencia <= 0:
        raise ValueError("Potência deve ser maior que zero.")
    if potencia > 5:
        raise ValueError(f"⚠️ Potência muito alta ({potencia:.2f} kW). Verifique se o valor está em W.")
    return potencia

# 🔹 Função: Validar horários
def validar_horarios(inicio, fim):
    """Garante que os horários estejam dentro do intervalo permitido (0–23)."""
    if not (0 <= inicio < 24) or not (0 <= fim <= 24):
        raise ValueError("⚠️ Os horários devem estar entre 0 e 23.")
    if inicio == fim:
                raise ValueError("Horários de início e fim não podem ser iguais. Use 0-23 para períodos válidos.")
    return True

# 🔹 Função: Calcular Consumo
def calcular_consumo(equipamentos, tarifas):
    """Retorna o consumo total horário, total diário e custo diário."""
    consumo_por_hora = [0.0] * 24
    for e in equipamentos:
        pot = e["potencia_kw"]
        uso = e["uso_horario"]
        for h in range(24):
            consumo_por_hora[h] += pot * uso[h]

    consumo_total = sum(consumo_por_hora)
    custo_total = sum(consumo_por_hora[h] * tarifas[h] for h in range(24))

    return consumo_por_hora, consumo_total, custo_total

# 🔹 Função: Otimizar Uso
def otimizar_uso(equipamentos, tarifas, inicio_func, fim_func):
    """Redistribui o mesmo número de horas de uso para horários permitidos e mais baratos,
    evitando concentrar tudo em uma única hora e respeitando horário do usuário.
    Prioriza horários fora de ponta (17h-21h) para economia, mas usa ponta se necessário."""

    # Definir faixa de uso permitido pelo usuário
    if inicio_func < fim_func:
        horario_permitido = list(range(inicio_func, fim_func))
    else:
        horario_permitido = list(range(inicio_func, 24)) + list(range(0, fim_func))

    equipamentos_otimizados = []

    for e in equipamentos:
        horas_uso = sum(e["uso_horario"]) # Total de horas que o equipamento é usado

        # Se o equipamento é de uso 24h, não mexe
        nome = e["nome"].lower()
        if nome in ["geladeira", "freezer", "roteador", "modem", "servidor"]:
            equipamentos_otimizados.append(e)
            continue

        # Se não houver hora permitida suficiente, não otimiza
        if horas_uso > len(horario_permitido):
            equipamentos_otimizados.append(e)
            continue

        # Ordena horários: primeiro fora de ponta (prioridade 0), depois ponta (prioridade 1), e dentro de cada grupo pelo custo
        horarios_ordenados = sorted(horario_permitido, key=lambda h: (1 if 17 <= h < 21 else 0, tarifas[h]))

        # Pega os horários mais baratos necessários, priorizando fora de ponta
        novos_horarios = horarios_ordenados[:horas_uso]

        # Cria vetor de uso 0/1
        novo_uso = [1 if h in novos_horarios else 0 for h in range(24)]

        equipamentos_otimizados.append({
            "nome": e["nome"],
            "potencia_kw": e["potencia_kw"],
            "uso_horario": novo_uso,
            "importancia": e.get("importancia", "média"),
        })

    return equipamentos_otimizados

# 🔹 Função: Gerar Recomendações e Relatório
def gerar_recomendacoes(equipamentos, tarifas, consumo_por_hora, tipo_local, inicio_func, fim_func):
    """Gera relatório e recomendações (compatível com front)."""
    rec = []

    # função interna
    def fora_func(h):
        if inicio_func < fim_func:
            return h < inicio_func or h >= fim_func
        else:
            return not (h >= inicio_func or h < fim_func)

    # --- alertas de funcionamento
    if any(e["uso_horario"][h] == 1 and fora_func(h)
           for e in equipamentos for h in range(24)):
        rec.append("⚠️ Há equipamentos ligados fora do horário de funcionamento.")

    # --- recomendações por equipamento
    for e in equipamentos:
        horas = sum(e["uso_horario"])
        nome = e["nome"].lower()
        excecoes_24h = ["geladeira", "freezer", "roteador", "modem", "servidor"]

        #É uma função por partes: cada faixa de valor ativa uma recomendação diferente.
        if nome in excecoes_24h:
            rec.append(f"✅ '{e['nome']}' é essencial (24h). Mantenha ventilação e limpeza adequadas.")
            continue
        
        if horas > 8 and e["importancia"] != "alta": 
            rec.append(f"⚙️ '{e['nome']}' está ligado por {horas}h ({e['importancia']}). Considere reduzir o tempo de uso.")
        elif horas > 8:
            rec.append(f"💡 '{e['nome']}' é importante e consome bastante ({horas}h). Avalie eficiência energética.")

    # --- consumo em horário de ponta
    consumo_ponta = sum(consumo_por_hora[h] for h in range(17, 21))
    if consumo_ponta > 0:
        rec.append("⚠️ Há consumo no horário de ponta (17h–21h). Evite ligar novos equipamentos nesse período.")
    else:
        rec.append("✅ Nenhum consumo identificado no horário de ponta. Excelente!")

    # --- pico de consumo
    hora_pico = consumo_por_hora.index(max(consumo_por_hora))
    rec.append(f"📈 Pico de consumo às {hora_pico}h.")

    # --- totais e projeções
    #Ele pega o cálculo do custo total e compara com um limite, classificando consumo como alto, médio ou baixo.
    consumo_total = sum(consumo_por_hora) 
    custo_total = sum(consumo_por_hora[h] * tarifas[h] for h in range(24))
    custo_fora = sum(consumo_por_hora[h] * tarifas[h] for h in range(0, 17)) + \
                 sum(consumo_por_hora[h] * tarifas[h] for h in range(21, 24))
    custo_ponta = sum(consumo_por_hora[h] * tarifas[h] for h in range(17, 21))

    dias_mes = 30
    custo_mensal = custo_total * dias_mes
    consumo_mensal = consumo_total * dias_mes
    perc_ponta = (custo_ponta / custo_total * 100) if custo_total else 0

    # --- equipamento mais caro
    custos = [(e["nome"], sum(e["potencia_kw"] * e["uso_horario"][h] * tarifas[h] for h in range(24))) #A função identifica qual equipamento mais gasta.
              for e in equipamentos]
    if not custos:
        mais_caro = ("Nenhum equipamento", 0.0)
        impacto = 0.0
    else:
        mais_caro = max(custos, key=lambda x: x[1])
        impacto = (mais_caro[1] / custo_total * 100) if custo_total else 0

    # --- relatório
    relatorio = f"""
=== Relatório de Consumo ===
Consumo diário: {consumo_total:.2f} kWh | Custo diário: R$ {custo_total:.2f}

=== Projeção Mensal (30 dias) ===
Consumo mensal estimado: {consumo_mensal:.2f} kWh
Custo mensal estimado: R$ {custo_mensal:.2f}

=== Custo por Faixa Horária ===
Fora de ponta (0h–17h, 21h–23h): R$ {custo_fora:.2f}
\n===Ponta (17h–21h): R$ {custo_ponta:.2f}
→ Ponta representa {perc_ponta:.1f}% do custo diário.

=== Análise Inteligente ===
💡 Equipamento com maior custo: '{mais_caro[0]}' ({impacto:.1f}% do total)
"""

    # --- Dicas gerais
    dicas = (
        """
🏠 DICAS PARA RESIDÊNCIAS:
- Evite uso intenso entre 17h–21h;
- Prefira horários entre 6h–17h ou após 21h;
- Desligue aparelhos em stand-by;
- Lâmpadas LED reduzem até 80% da iluminação;
- Chuveiro e ferro elétrico devem ser usados fora da ponta.
"""
        if tipo_local == "residência"
        else
        """
🏢 DICAS PARA EMPRESAS:
- Evite operação pesada no horário de ponta;
- Mantenha manutenção em motores e compressores;
- Agende máquinas de alto consumo para fora de ponta;
- Prefira equipamentos com selo Procel A.
"""
    )

    return "\n".join(rec) + "\n\n" + relatorio + dicas #O sistema pega o resultado numérico e transforma em orientações práticas para o usuário.