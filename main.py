import flet as ft
from consumoEnerFuncoes import (
    calcular_consumo,
    otimizar_uso,
    gerar_recomendacoes,
    tratar_potencia,
    validar_horarios
)
import matplotlib.pyplot as plt
import io
import base64

plt.switch_backend("Agg")  # Backend sem GUI

def app(page: ft.Page):
    page.title = "💡 Simulador de Consumo de Energia"
    page.theme_mode = "light"
    page.scroll = "auto"

    equipamentos = []

    # Controle para mostrar mensagem quando tipo local muda
    def tipo_local_mudou(e):
        obs_text.visible = tipo_local.value == "residência"
        page.update()

    tipo_local = ft.Dropdown(
        label="Tipo de local",
        options=[
            ft.dropdown.Option("residência"),
            ft.dropdown.Option("empresa"),
        ],
        width=300,
        on_change=tipo_local_mudou,
    )

    inicio_func = ft.TextField(label="Início de uso (0–23)", width=150)
    fim_func = ft.TextField(label="Término de uso (0–23)", width=150)

    obs_text = ft.Text(
        "OBS: O período início e fim para residência refere-se ao tempo em que há pessoas em casa.",
        size=13,
        italic=True,
        color=ft.Colors.GREY_600,
        visible=False,
    )

    # Campos para cadastro de equipamentos
    nome_input = ft.TextField(label="Nome do equipamento", width=200)
    potencia_input = ft.TextField(label="Potência (ex: 100W ou 0.1kW)", width=160)
    inicio_input = ft.TextField(label="Início (0–23)", width=100)
    fim_input = ft.TextField(label="Término (0–23)", width=100)
    importancia_input = ft.Dropdown(
        label="Importância",
        options=[
            ft.dropdown.Option("baixa"),
            ft.dropdown.Option("média"),
            ft.dropdown.Option("alta"),
        ],
        width=150,
    )

    lista_equipamentos = ft.ListView(expand=True, spacing=5, height=180)
    resultado_texto = ft.Text("", size=16, selectable=True)
    recomendacoes_texto = ft.Markdown("", selectable=True)
    imagem_grafico = ft.Image(width=750, height=340, visible=False)
    mensagem_inicial = ft.Text(
        "🔹 O gráfico será exibido aqui após o cálculo.",
        size=14,
        italic=True,
        color=ft.Colors.GREY_600,
        visible=True,
    )

    progresso = ft.ProgressRing(visible=False, color="blue")

    # Adicionar equipamento à lista
    def adicionar_equipamento(e):
        try:
            nome = nome_input.value.strip()
            pot_raw = potencia_input.value.strip()
            inicio = int(inicio_input.value)
            fim = int(fim_input.value)
            importancia = importancia_input.value or "não definida"  # corrige None

            if not nome:
                raise ValueError("Informe o nome do equipamento.")

            potencia = tratar_potencia(pot_raw)

            if not (0 <= inicio < 24 and 0 <= fim <= 24):
                raise ValueError("⚠️ Horário inválido. Use números entre 0 e 23.")
            if inicio == fim:
                raise ValueError("Horários de início e fim não podem ser iguais. Use 0-23 para períodos válidos.")

            uso = [1 if inicio <= h < fim or (inicio > fim and (h >= inicio or h < fim)) else 0 for h in range(24)]
            

            equipamentos.append(
                {
                    "nome": nome,
                    "potencia_kw": potencia,
                    "uso_horario": uso,
                    "importancia": importancia,
                }
            )

            lista_equipamentos.controls.append(
                ft.Text(f"{nome} - {potencia:.3f} kW ({inicio}h–{fim}h, {importancia})", color=ft.Colors.GREY_800)
            )

            nome_input.value = ""
            potencia_input.value = ""
            inicio_input.value = ""
            fim_input.value = ""
            importancia_input.value = None
            page.update()

        except ValueError as err:
            page.snack_bar = ft.SnackBar(ft.Text(str(err)), open=True)
            page.update()
        except Exception:
            page.snack_bar = ft.SnackBar(
                ft.Text("⚠️ Preencha corretamente todos os campos (ex: 100W, 0.1kW ou 0.5)."),
                open=True,
            )
            page.update()

    # Calcular e mostrar resultados + gráfico 48h
    def calcular(e):
        if not equipamentos:
            page.snack_bar = ft.SnackBar(ft.Text("Nenhum equipamento adicionado."), open=True)
            page.update()
            return

        progresso.visible = True
        page.update()

        # Tarifas exemplo Pernambuco
        tarifas = []
        for h in range(24):
            if 0 <= h < 17 or h >= 21:
                tarifas.append(0.65143)
            elif 17 <= h < 21:
                tarifas.append(1.22503)
            else:
                tarifas.append(1.07182)

        try:
            if inicio_func.value.strip() == "" or fim_func.value.strip() == "":
                raise ValueError("Períodos de uso não preenchidos.")
            ini_func = int(inicio_func.value)
            fim_func_int = int(fim_func.value)

            validar_horarios(ini_func, fim_func_int)
        except ValueError as err:
            page.snack_bar = ft.SnackBar(ft.Text(str(err)), open=True)
            progresso.visible = False
            page.update()
            return
        except Exception:
            page.snack_bar = ft.SnackBar(
                ft.Text("⚠️ Períodos de uso inválidos. Use números entre 0 e 23."), 
                open=True
            )
            progresso.visible = False
            page.update()
            return

        consumo_hora, consumo_total, custo_total = calcular_consumo(equipamentos, tarifas)
        equipamentos_otimizados = otimizar_uso(equipamentos, tarifas, ini_func, fim_func_int)
        consumo_hora_opt, consumo_total_opt, custo_total_opt = calcular_consumo(equipamentos_otimizados, tarifas)

        economia = custo_total - custo_total_opt
        percent = (economia / custo_total * 100) if custo_total > 0 else 0

        horas_2d = list(range(48))
        consumo_hora_2d = consumo_hora + consumo_hora
        consumo_hora_opt_2d = consumo_hora_opt + consumo_hora_opt

        plt.figure(figsize=(12, 5))
        plt.plot(horas_2d, consumo_hora_2d, "o-", label="Antes", color="tab:blue")
        plt.plot(horas_2d, consumo_hora_opt_2d, "s--", label="Depois", color="tab:orange")

        # Aplica horários de ponta e usuário em casa, habilitando legenda uma única vez
        def span_usuario_em_casa(start, end):
            
            first = True  # controle para legenda só na primeira faixa visível

            if start < end:
                plt.axvspan(start, end, color="yellow", alpha=0.3, label="Usuário em casa" if first else "")
                plt.axvspan(start + 24, end + 24, color="yellow", alpha=0.3)
            else:
                plt.axvspan(start, 24, color="yellow", alpha=0.3, label="Usuário em casa" if first else "")
                plt.axvspan(0, end, color="yellow", alpha=0.3)
                plt.axvspan(start + 24, 48, color="yellow", alpha=0.3)
                plt.axvspan(24, end + 24, color="yellow", alpha=0.3)

        plt.axvspan(17, 21, color="red", alpha=0.15, label="Horário de Ponta")
        plt.axvspan(17+24, 21+24, color="red", alpha=0.15)

        span_usuario_em_casa(ini_func, fim_func_int)

        plt.title("Consumo de Energia - Antes x Depois (2 dias)")
        plt.xlabel("Hora do Dia")
        plt.ylabel("Consumo (kWh)")
        plt.xlim(0, 48)
        plt.xticks(
            list(range(0, 49, 2)),
            [f"{h % 24}h" if h < 24 else f"{h % 24}h (Dia 2)" for h in range(0, 49, 2)],
            rotation=45,
        )
        plt.grid(True, linestyle="--", alpha=0.4)
        plt.legend()
        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format="png")
        plt.close()
        buf.seek(0)
        grafico_base64 = base64.b64encode(buf.read()).decode("utf-8")

        imagem_grafico.src_base64 = grafico_base64
        imagem_grafico.visible = True
        mensagem_inicial.visible = False
        progresso.visible = False

        recomendacoes = gerar_recomendacoes(
            equipamentos,
            tarifas,
            consumo_hora,
            tipo_local.value,
            ini_func,
            fim_func_int,
        )

        recomendacoes_texto.value = f"### 📋 Recomendações de Economia:\n{recomendacoes}"
        resultado_texto.value = (
            f"Antes da otimização: {consumo_total:.2f} kWh | R$ {custo_total:.2f}\n"
            f"Depois da otimização: {consumo_total_opt:.2f} kWh | R$ {custo_total_opt:.2f}\n"
            f"💰 Economia estimada: R$ {economia:.2f} ({percent:.1f}%)"
        )
        page.update()

    # Layout da página
    page.add(
        ft.Column(
            [
                ft.Text("💡 Simulador de Consumo de Energia", size=22, weight="bold"),
                ft.Row([tipo_local, ft.Row([inicio_func, fim_func])]),
                obs_text,
                ft.Divider(),
                ft.Text("📦 Cadastro de Equipamentos", size=18, weight="bold"),
                ft.Row([nome_input, potencia_input, inicio_input, fim_input, importancia_input]),
                ft.ElevatedButton("Adicionar Equipamento", on_click=adicionar_equipamento),
                lista_equipamentos,
                ft.Divider(),
                ft.ElevatedButton("⚙️ Calcular Consumo e Otimização", on_click=calcular),
                progresso,
                ft.Card(content=ft.Container(content=resultado_texto, padding=10)),
                mensagem_inicial,
                imagem_grafico,
                ft.Card(content=ft.Container(content=recomendacoes_texto, padding=15)),
            ],
            scroll="auto",
            expand=True,
        )
    )

ft.app(target=app)