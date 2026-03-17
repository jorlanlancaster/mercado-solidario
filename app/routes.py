from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from app import db
from app.models import (
    Family, Product, CreditTransaction,
    Atendimento, AtendimentoItem,
    Donation, DonationItem
)
from flask import send_file
import csv
import io
from sqlalchemy import func


from datetime import datetime, date



main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def home():
    return redirect(url_for("main.painel"))


# @main_bp.route("/painel")
# @login_required
# def painel():
#     return render_template("painel.html")


@main_bp.route("/painel")
@login_required
def painel():
    # KPIs (cards)
    familias_ativas = db.session.query(func.count(Family.id)).filter(Family.ativo == True).scalar() or 0
    produtos_total = db.session.query(func.count(Product.id)).filter(Product.ativo == True).scalar() or 0
    doacoes_total = db.session.query(func.count(Donation.id)).scalar() or 0
    atendimentos_total = db.session.query(func.count(Atendimento.id)).scalar() or 0

    # Estoque baixo (top 7)
    estoque_baixo = (
        Product.query
        .filter(Product.ativo == True)
        .filter(Product.estoque_atual <= Product.estoque_minimo)
        .order_by(Product.estoque_atual.asc())
        .limit(7)
        .all()
    )

    # Últimas doações (top 5)
    ult_doacoes = (
        Donation.query
        .order_by(Donation.id.desc())
        .limit(5)
        .all()
    )

    # Últimos atendimentos (top 5)
    ult_atendimentos = (
        Atendimento.query
        .order_by(Atendimento.id.desc())
        .limit(5)
        .all()
    )

    # =========================
    # META DO MÊS (Doações)
    # =========================
    META_DOACOES_MES = 30  # <-- ajuste aqui sua meta mensal

    hoje = date.today()
    inicio_mes = datetime(hoje.year, hoje.month, 1)

    # calcula início do próximo mês
    if hoje.month == 12:
        inicio_prox_mes = datetime(hoje.year + 1, 1, 1)
    else:
        inicio_prox_mes = datetime(hoje.year, hoje.month + 1, 1)

    doacoes_mes = (
        db.session.query(func.count(Donation.id))
        .filter(Donation.created_at >= inicio_mes)
        .filter(Donation.created_at < inicio_prox_mes)
        .scalar()
        or 0
    )

    if META_DOACOES_MES > 0:
        meta_pct = int(round((doacoes_mes / META_DOACOES_MES) * 100))
    else:
        meta_pct = 0

    # trava 0..100
    meta_pct = max(0, min(100, meta_pct))

    return render_template(
        "painel.html",
        familias_ativas=int(familias_ativas),
        produtos_total=int(produtos_total),
        doacoes_total=int(doacoes_total),
        atendimentos_total=int(atendimentos_total),
        estoque_baixo=estoque_baixo,
        ult_doacoes=ult_doacoes,
        ult_atendimentos=ult_atendimentos,
        meta_pct=meta_pct,           # <-- usado pelo “enchimento”
        doacoes_mes=int(doacoes_mes), # (opcional, útil se quiser mostrar número)
        meta_doacoes_mes=int(META_DOACOES_MES) # (opcional)
    )


# ----------------------------
# FAMÍLIAS
# ----------------------------
@main_bp.route("/familias")
@login_required
def familias_listar():
    familias = Family.query.order_by(Family.id.desc()).all()
    return render_template("familias_listar.html", familias=familias)


@main_bp.route("/familias/nova", methods=["GET", "POST"])
@login_required
def familias_nova():
    if request.method == "POST":
        nome = request.form.get("responsavel_nome", "").strip()
        if not nome:
            flash("Informe o nome do responsável.")
            return redirect(url_for("main.familias_nova"))

        fam = Family(
            responsavel_nome=nome,
            telefone=request.form.get("telefone", "").strip(),
            endereco=request.form.get("endereco", "").strip(),
            bairro=request.form.get("bairro", "").strip(),
            qtd_membros=_to_int(request.form.get("qtd_membros", "")),
            observacoes=request.form.get("observacoes", "").strip(),
            ativo=True
        )
        db.session.add(fam)
        db.session.commit()
        flash("Família cadastrada com sucesso.")
        return redirect(url_for("main.familias_listar"))

    return render_template("familias_form.html", familia=None)


@main_bp.route("/familias/<int:familia_id>/editar", methods=["GET", "POST"])
@login_required
def familias_editar(familia_id):
    familia = Family.query.get_or_404(familia_id)

    if request.method == "POST":
        nome = request.form.get("responsavel_nome", "").strip()
        if not nome:
            flash("Informe o nome do responsável.")
            return redirect(url_for("main.familias_editar", familia_id=familia_id))

        familia.responsavel_nome = nome
        familia.telefone = request.form.get("telefone", "").strip()
        familia.endereco = request.form.get("endereco", "").strip()
        familia.bairro = request.form.get("bairro", "").strip()
        familia.qtd_membros = _to_int(request.form.get("qtd_membros", ""))
        familia.observacoes = request.form.get("observacoes", "").strip()
        familia.ativo = True if request.form.get("ativo") == "on" else False

        db.session.commit()
        flash("Família atualizada.")
        return redirect(url_for("main.familias_listar"))

    return render_template("familias_form.html", familia=familia)


@main_bp.route("/familias/<int:familia_id>/inativar", methods=["POST"])
@login_required
def familias_inativar(familia_id):
    familia = Family.query.get_or_404(familia_id)
    familia.ativo = False
    db.session.commit()
    flash("Família inativada.")
    return redirect(url_for("main.familias_listar"))


# ----------------------------
# PRODUTOS / ESTOQUE
# ----------------------------
@main_bp.route("/produtos")
@login_required
def produtos_listar():
    produtos = Product.query.order_by(Product.id.desc()).all()
    return render_template("produtos_listar.html", produtos=produtos)


@main_bp.route("/produtos/novo", methods=["GET", "POST"])
@login_required
def produtos_novo():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        if not nome:
            flash("Informe o nome do produto.")
            return redirect(url_for("main.produtos_novo"))

        p = Product(
            nome=nome,
            categoria=request.form.get("categoria", "").strip(),
            unidade=request.form.get("unidade", "").strip(),
            estoque_atual=_to_int(request.form.get("estoque_atual", "")) or 0,
            estoque_minimo=_to_int(request.form.get("estoque_minimo", "")) or 0,
            preco=_to_int(request.form.get("preco", "0")) or 0,
            ativo=True
        )
        db.session.add(p)
        db.session.commit()

        flash("Produto cadastrado com sucesso.")
        return redirect(url_for("main.produtos_listar"))

    return render_template("produtos_form.html", produto=None)


@main_bp.route("/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
@login_required
def produtos_editar(produto_id):
    produto = Product.query.get_or_404(produto_id)

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        if not nome:
            flash("Informe o nome do produto.")
            return redirect(url_for("main.produtos_editar", produto_id=produto_id))

        produto.nome = nome
        produto.categoria = request.form.get("categoria", "").strip()
        produto.unidade = request.form.get("unidade", "").strip()
        produto.estoque_atual = _to_int(request.form.get("estoque_atual", "")) or 0
        produto.estoque_minimo = _to_int(request.form.get("estoque_minimo", "")) or 0
        produto.preco = _to_int(request.form.get("preco", "")) or 0
        produto.ativo = True if request.form.get("ativo") == "on" else False

        db.session.commit()
        flash("Produto atualizado.")
        return redirect(url_for("main.produtos_listar"))

    return render_template("produtos_form.html", produto=produto)


@main_bp.route("/produtos/<int:produto_id>/inativar", methods=["POST"])
@login_required
def produtos_inativar(produto_id):
    produto = Product.query.get_or_404(produto_id)
    produto.ativo = False
    db.session.commit()
    flash("Produto inativado.")
    return redirect(url_for("main.produtos_listar"))


# ----------------------------
# DOAÇÕES (ENTRADA DE ESTOQUE)
# ----------------------------
@main_bp.route("/doacoes")
@login_required
def doacoes_listar():
    doacoes = Donation.query.order_by(Donation.id.desc()).all()
    return render_template("doacoes_listar.html", doacoes=doacoes)


@main_bp.route("/doacoes/nova", methods=["GET", "POST"])
@login_required
def doacoes_nova():
    produtos = Product.query.filter_by(ativo=True).order_by(Product.nome.asc()).all()

    origens_padrao = [
        "Culto (Domingo manhã)",
        "Culto (Domingo noite)",
        "Célula / Pequeno Grupo",
        "Empresa Parceira",
        "Campanha Instagram",
        "Campanha WhatsApp",
        "Doação Avulsa",
        "Outros",
    ]

    if request.method == "POST":
        origem = request.form.get("origem", "").strip()
        obs = request.form.get("observacao", "").strip()

        origem_outros = request.form.get("origem_outros", "").strip()
        if origem == "Outros" and origem_outros:
            origem = f"Outros: {origem_outros}"

        if not origem:
            flash("Informe a origem da doação.")
            return redirect(url_for("main.doacoes_nova"))


        # Coleta itens (até 8 linhas)
        itens = []
        for i in range(1, 9):
            pid = _to_int(request.form.get(f"produto_{i}", ""))
            quantidade = _to_int(request.form.get(f"qtd_{i}", "")) or 0
            if pid and quantidade > 0:
                produto = Product.query.get_or_404(pid)
                itens.append((produto, quantidade))

        if not itens:
            flash("Informe pelo menos 1 item doado.")
            return redirect(url_for("main.doacoes_nova"))

        d = Donation(origem=origem, observacao=obs)
        db.session.add(d)
        db.session.flush()  # pega d.id

        for produto, quantidade in itens:
            produto.estoque_atual = int(produto.estoque_atual or 0) + int(quantidade)

            di = DonationItem(
                donation_id=d.id,
                product_id=produto.id,
                quantidade=int(quantidade)
            )
            db.session.add(di)

        

        db.session.commit()
        flash("Doação registrada com sucesso.")
        return redirect(url_for("main.doacoes_listar"))

    # GET (abrir tela)
    return render_template("doacoes_form.html", produtos=produtos, origens=origens_padrao)



@main_bp.route("/doacoes/<int:doacao_id>")
@login_required
def doacoes_detalhe(doacao_id):
    doacao = Donation.query.get_or_404(doacao_id)
    return render_template("doacoes_detalhe.html", doacao=doacao)



# ----------------------------
# CRÉDITOS (CRÉDITO SOLIDÁRIO)
# ----------------------------
@main_bp.route("/creditos")
@login_required
def creditos_listar():
    familias = Family.query.order_by(Family.responsavel_nome.asc()).all()
    return render_template("creditos_listar.html", familias=familias)


@main_bp.route("/creditos/<int:familia_id>/conceder", methods=["GET", "POST"])
@login_required
def creditos_conceder(familia_id):
    familia = Family.query.get_or_404(familia_id)

    if request.method == "POST":
        qtd = _to_int(request.form.get("quantidade", "")) or 0
        obs = request.form.get("observacao", "").strip()

        if qtd <= 0:
            flash("Informe uma quantidade válida (maior que zero).")
            return redirect(url_for("main.creditos_conceder", familia_id=familia_id))

        familia.saldo_creditos = int(familia.saldo_creditos or 0) + int(qtd)

        t = CreditTransaction(
            family_id=familia.id,
            tipo="entrada",
            valor=int(qtd),
            descricao=obs or "Crédito Solidário concedido"
        )
        db.session.add(t)
        db.session.commit()

        flash("Créditos concedidos com sucesso.")
        return redirect(url_for("main.creditos_listar"))

    return render_template("creditos_form.html", familia=familia)


@main_bp.route("/creditos/<int:familia_id>/historico")
@login_required
def creditos_historico(familia_id):
    familia = Family.query.get_or_404(familia_id)
    historico = (
        CreditTransaction.query
        .filter_by(family_id=familia.id)
        .order_by(CreditTransaction.id.desc())
        .all()
    )
    return render_template("creditos_historico.html", familia=familia, historico=historico)


# ----------------------------
# ATENDIMENTOS (BAIXA AUTOMÁTICA)
# ----------------------------
@main_bp.route("/atendimentos")
@login_required
def atendimentos_listar():
    atendimentos = Atendimento.query.order_by(Atendimento.id.desc()).all()
    return render_template("atendimentos_listar.html", atendimentos=atendimentos)


@main_bp.route("/atendimentos/<int:atendimento_id>")
@login_required
def atendimentos_detalhe(atendimento_id):
    atendimento = Atendimento.query.get_or_404(atendimento_id)
    return render_template("atendimentos_detalhe.html", atendimento=atendimento)


@main_bp.route("/atendimentos/novo", methods=["GET", "POST"])
@login_required
def atendimentos_novo():
    familias = Family.query.filter_by(ativo=True).order_by(Family.responsavel_nome.asc()).all()
    produtos = Product.query.filter_by(ativo=True).order_by(Product.nome.asc()).all()

    if request.method == "POST":
        familia_id = _to_int(request.form.get("familia_id", ""))
        obs = request.form.get("observacao", "").strip()

        if not familia_id:
            flash("Selecione uma família.")
            return redirect(url_for("main.atendimentos_novo"))

        familia = Family.query.get_or_404(familia_id)

        itens = []
        total_valor = 0

        for i in range(1, 6):
            pid = _to_int(request.form.get(f"produto_{i}", ""))
            qtd = _to_int(request.form.get(f"qtd_{i}", "")) or 0

            if pid and qtd > 0:
                produto = Product.query.get_or_404(pid)
                preco = int(produto.preco or 0)
                subtotal = int(qtd) * preco

                itens.append((produto, int(qtd), preco, subtotal))
                total_valor += subtotal

        if total_valor == 0:
            flash("Informe pelo menos 1 item.")
            return redirect(url_for("main.atendimentos_novo"))

        saldo = int(familia.saldo_creditos or 0)
        if saldo < total_valor:
            flash(f"Saldo insuficiente. Saldo atual: R$ {saldo}. Total: R$ {total_valor}.")
            return redirect(url_for("main.atendimentos_novo"))

        for produto, qtd, preco, subtotal in itens:
            estoque = int(produto.estoque_atual or 0)
            if estoque < qtd:
                flash(f"Estoque insuficiente para {produto.nome}. Estoque: {estoque}. Solicitado: {qtd}.")
                return redirect(url_for("main.atendimentos_novo"))

        atendimento = Atendimento(
            family_id=familia.id,
            total_valor=int(total_valor),
            observacao=obs
        )
        db.session.add(atendimento)
        db.session.flush()

        for produto, qtd, preco, subtotal in itens:
            produto.estoque_atual = int(produto.estoque_atual or 0) - qtd

            ai = AtendimentoItem(
                atendimento_id=atendimento.id,
                product_id=produto.id,
                quantidade=qtd,
                preco_unitario=preco,
                subtotal=subtotal
            )
            db.session.add(ai)

        familia.saldo_creditos = int(familia.saldo_creditos or 0) - int(total_valor)

        t = CreditTransaction(
            family_id=familia.id,
            tipo="saida",
            valor=int(total_valor),
            descricao=obs or "Atendimento realizado (baixa automática)"
        )
        db.session.add(t)

        db.session.commit()
        flash("Atendimento registrado com sucesso.")
        return redirect(url_for("main.atendimentos_listar"))

    return render_template("atendimentos_form.html", familias=familias, produtos=produtos)

from sqlalchemy import func

@main_bp.route("/financeiro")
@login_required
def financeiro():
    # Créditos
    saldo_total_familias = db.session.query(
        func.coalesce(func.sum(Family.saldo_creditos), 0)
    ).scalar()

    total_entradas = db.session.query(
        func.coalesce(func.sum(CreditTransaction.valor), 0)
    ).filter(CreditTransaction.tipo == "entrada").scalar()

    total_saidas = db.session.query(
        func.coalesce(func.sum(CreditTransaction.valor), 0)
    ).filter(CreditTransaction.tipo == "saida").scalar()

    saldo_liquido = int(total_entradas or 0) - int(total_saidas or 0)

    # Doações por origem (top 8) -> qtde doações + total itens + última data
    top_origens = db.session.query(
        Donation.origem.label("origem"),
        func.count(func.distinct(Donation.id)).label("qtd_doacoes"),
        func.coalesce(func.sum(DonationItem.quantidade), 0).label("total_itens"),
        func.max(Donation.created_at).label("ultima_doacao"),
    ).outerjoin(
        DonationItem, DonationItem.donation_id == Donation.id
    ).group_by(
        Donation.origem
    ).order_by(
        func.coalesce(func.sum(DonationItem.quantidade), 0).desc(),
        func.count(func.distinct(Donation.id)).desc()
    ).limit(8).all()

    # Produtos mais doados (top 10) -> quantidade total + em quantas doações apareceu
    top_produtos_doados = db.session.query(
        Product.nome.label("produto"),
        func.coalesce(func.sum(DonationItem.quantidade), 0).label("quantidade"),
        func.count(func.distinct(DonationItem.donation_id)).label("qtd_doacoes"),
    ).join(
        DonationItem, DonationItem.product_id == Product.id
    ).group_by(
        Product.id
    ).order_by(
        func.coalesce(func.sum(DonationItem.quantidade), 0).desc(),
        func.count(func.distinct(DonationItem.donation_id)).desc()
    ).limit(10).all()

    # Produtos mais consumidos (top 10) -> quantidade total + em quantos atendimentos apareceu
    top_produtos_consumidos = db.session.query(
        Product.nome.label("produto"),
        func.coalesce(func.sum(AtendimentoItem.quantidade), 0).label("quantidade"),
        func.count(func.distinct(AtendimentoItem.atendimento_id)).label("qtd_atendimentos"),
    ).join(
        AtendimentoItem, AtendimentoItem.product_id == Product.id
    ).group_by(
        Product.id
    ).order_by(
        func.coalesce(func.sum(AtendimentoItem.quantidade), 0).desc(),
        func.count(func.distinct(AtendimentoItem.atendimento_id)).desc()
    ).limit(10).all()

    return render_template(
        "financeiro.html",
        saldo_total_familias=int(saldo_total_familias or 0),
        total_entradas=int(total_entradas or 0),
        total_saidas=int(total_saidas or 0),
        saldo_liquido=int(saldo_liquido or 0),
        top_origens=top_origens,
        top_produtos_doados=top_produtos_doados,
        top_produtos_consumidos=top_produtos_consumidos,
    )


@main_bp.route("/relatorios")
@login_required
def relatorios():
    return render_template("relatorios.html")


@main_bp.route("/relatorios/atendimentos.csv")
@login_required
def relatorio_atendimentos_csv():
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")

    writer.writerow(["ID", "Data", "Familia", "Total_R$", "Itens", "Observacao"])

    atendimentos = Atendimento.query.order_by(Atendimento.id.desc()).all()
    for a in atendimentos:
        data = a.created_at.strftime("%d/%m/%Y %H:%M") if a.created_at else ""
        familia = a.family.responsavel_nome if a.family else ""
        writer.writerow([a.id, data, familia, int(a.total_valor or 0), len(a.itens or []), a.observacao or ""])

    mem = io.BytesIO()
    mem.write(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)

    return send_file(
        mem,
        mimetype="text/csv",
        as_attachment=True,
        download_name="atendimentos.csv"
    )


@main_bp.route("/relatorios/doacoes.csv")
@login_required
def relatorio_doacoes_csv():
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")

    writer.writerow(["ID", "Data", "Origem", "Itens_resumo", "Observacao"])

    doacoes = Donation.query.order_by(Donation.id.desc()).all()
    for d in doacoes:
        data = d.created_at.strftime("%d/%m/%Y %H:%M") if d.created_at else ""
        origem = getattr(d, "origem", None) or getattr(d, "canal_origem", None) or ""
        itens_resumo = ", ".join([f"{it.product.nome} x{getattr(it,'qtd', None) or getattr(it,'quantidade', 0)}" for it in (d.itens or [])])
        writer.writerow([d.id, data, origem, itens_resumo, d.observacao or ""])

    mem = io.BytesIO()
    mem.write(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)

    return send_file(
        mem,
        mimetype="text/csv",
        as_attachment=True,
        download_name="doacoes.csv"
    )


@main_bp.route("/relatorios/creditos.csv")
@login_required
def relatorio_creditos_csv():
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")

    writer.writerow(["ID", "Data", "Familia", "Tipo", "Valor_R$", "Descricao"])

    movs = CreditTransaction.query.order_by(CreditTransaction.id.desc()).all()
    for m in movs:
        data = m.created_at.strftime("%d/%m/%Y %H:%M") if m.created_at else ""
        familia = m.family.responsavel_nome if getattr(m, "family", None) else ""
        writer.writerow([m.id, data, familia, m.tipo, int(m.valor or 0), m.descricao or ""])

    mem = io.BytesIO()
    mem.write(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)

    return send_file(
        mem,
        mimetype="text/csv",
        as_attachment=True,
        download_name="creditos.csv"
    )




def _to_int(value):
    try:
        v = str(value).strip()
        return int(v) if v else None
    except ValueError:
        return None
