import random
import re
import discord
from discord.ext import commands
from datetime import datetime
import json
import os
from dotenv import load_dotenv
import asyncio
from collections import defaultdict
import time
from flask import Flask
from threading import Thread

# ================== CARREGA .ENV ==================
load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
ID_CANAL_STATUS = 1497646983287144568

# --- SISTEMA DE CONFIG (JSON) ---
def carregar_json(caminho):
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Erro ao ler {caminho}: {e}")
    return {}

def salvar_json(caminho, dados):
    try:
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Erro ao salvar {caminho}: {e}")

# ================== EMOJIS NEUTROS ==================
EMOJIS = {
    "aura":   "✨",
    "laugh":  "💬",
    "rage":   "⚠️",
    "think":  "💬",
}

# ================== AUTOMOD ANTI-RAID ==================
AUTOMOD_JANELA_SEGUNDOS = 5
AUTOMOD_MSGS_MUTE = 15
AUTOMOD_CANAIS_KICK = 3
AUTOMOD_DURACAO_MUTE = 120

raid_tracker = defaultdict(lambda: {"timestamps": [], "canais": set()})

async def automod_check(message):
    if message.author.bot or not message.guild or message.author.guild_permissions.administrator:
        return

    user_id = message.author.id
    agora = time.time()
    dados = raid_tracker[user_id]

    dados["timestamps"] = [t for t in dados["timestamps"] if agora - t < AUTOMOD_JANELA_SEGUNDOS]

    if "canais_tempo" not in dados:
        dados["canais_tempo"] = []
    dados["canais_tempo"] = [(c, t) for c, t in dados["canais_tempo"] if agora - t < AUTOMOD_JANELA_SEGUNDOS]
    dados["canais"] = {c for c, t in dados["canais_tempo"]}

    dados["timestamps"].append(agora)
    dados["canais_tempo"].append((message.channel.id, agora))
    dados["canais"].add(message.channel.id)

    qtd_msgs = len(dados["timestamps"])
    qtd_canais = len(dados["canais"])

    if qtd_canais >= AUTOMOD_CANAIS_KICK:
        del raid_tracker[user_id]
        try:
            await message.author.kick(reason="[AutoMod Peteca] Raid detectado: mensagens em múltiplos canais.")
            await log_status(f"🚨 **AUTOMOD - KICK:** {message.author} (ID: {message.author.id}) mandou msgs em **{qtd_canais} canais diferentes** em {AUTOMOD_JANELA_SEGUNDOS}s.")
            await message.channel.send(f"🚨 **{message.author.display_name}** foi kickado pelo AutoMod. Comportamento de raid detectado! {EMOJIS['rage']}")

            limite_tempo = discord.utils.utcnow() - __import__('datetime').timedelta(hours=12)
            apagadas = 0
            for canal in message.guild.text_channels:
                try:
                    msgs_usuario = [m async for m in canal.history(after=limite_tempo, limit=500) if m.author.id == message.author.id]
                    if msgs_usuario:
                        await canal.delete_messages(msgs_usuario)
                        apagadas += len(msgs_usuario)
                except (discord.Forbidden, discord.HTTPException):
                    pass
            if apagadas:
                await log_status(f"🧹 **AUTOMOD - PURGE:** {apagadas} mensagens das últimas 12h de {message.author} apagadas.")
        except discord.Forbidden:
            await log_status(f"⚠️ AutoMod tentou kickar {message.author} mas não tem permissão.")
        return

    if qtd_msgs >= AUTOMOD_MSGS_MUTE:
        del raid_tracker[user_id]
        try:
            duracao = discord.utils.utcnow() + __import__('datetime').timedelta(seconds=AUTOMOD_DURACAO_MUTE)
            await message.author.timeout(duracao, reason="[AutoMod Peteca] Spam detectado.")
            await log_status(f"🔇 **AUTOMOD - MUTE:** {message.author} (ID: {message.author.id}) mandou **{qtd_msgs} msgs** em {AUTOMOD_JANELA_SEGUNDOS}s no mesmo canal.")
            await message.channel.send(f"🔇 **{message.author.display_name}** foi mutado por {AUTOMOD_DURACAO_MUTE // 60} minutos. Calminha no spam! {EMOJIS['rage']}")
        except discord.Forbidden:
            await log_status(f"⚠️ AutoMod tentou mutar {message.author} mas não tem permissão.")

# ================== CONFIGURAÇÃO DO DISCORD ==================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)
startup_time = datetime.now()
CONFIG_PATH = "config_servidores.json"

def carregar_config(guild_id: int) -> dict:
    dados = carregar_json(CONFIG_PATH)
    return dados.get(str(guild_id), {})

def salvar_config(guild_id: int, config: dict):
    dados = carregar_json(CONFIG_PATH)
    dados[str(guild_id)] = config
    salvar_json(CONFIG_PATH, dados)

async def log_status(msg):
    canal = bot.get_channel(ID_CANAL_STATUS)
    if canal:
        timestamp = datetime.now().strftime("%H:%M:%S")
        await canal.send(f"🛰️ [`{timestamp}`] **Sistema Peteca:** {msg}")

# ================== BOAS-VINDAS ==================
@bot.event
async def on_member_join(member):
    config = carregar_config(member.guild.id)
    canal_id = config.get("canal_boas_vindas", 1497982869790789795)
    canal = member.guild.get_channel(canal_id)
    if not canal: return

    mensagem = (
        f"➡️ **<@{member.id}>**\n"
        f"```ini\n"
        f"PETECA.EXE // BOOT SEQUENCE INIT\n\n"
        f"[OK] Peteca.system loaded.\n"
        f"[OK] Importing modules: events, moderation...\n"
        f"[>>] Scanning for new users...\n"
        f"[>>] User detected: {member.display_name}\n"
        f"[>>] Fetching profile data...\n"
        f"[>>] Access level: GRANTED.\n"
        f"-----------------------------------------\n"
        f"STATUS: CONNECTION ESTABLISHED\n"
        f"-----------------------------------------\n"
        f"```\n"
        f"> Bem-vindo(a) à Biblioteca Ananse.\n"
        f"> 🖥️ >>> Use `!ajuda` para ver os comandos disponíveis.\n"
        f"> 📑 >>> Leia as regras do servidor.\n\n"
        f"```python\n"
        f"if member.is_new():\n"
        f"    print(\"Peteca diz: sua conexão foi registrada.\")\n"
        f"```\n"
        f"```ini\n"
        f"-----------------------------------------\n"
        f"LRR://ACCESS_GRANTED\n"
        f"-----------------------------------------\n"
        f"```\n"
        f">>> USER_ID=`\"{member.id}\"`"
    )
    await canal.send(mensagem)

@bot.event
async def on_member_remove(member):
    config = carregar_config(member.guild.id)
    canal_id = config.get("canal_boas_vindas", 1497982869790789795)
    canal = member.guild.get_channel(canal_id)
    if not canal: return

    mensagem = (
        f"⬅️ **{member.display_name}**\n"
        f"```ini\n"
        f"PETECA.EXE // SESSION TERMINATED\n\n"
        f"[OK] Saving user data...\n"
        f"[OK] Closing active connections...\n"
        f"[>>] User: {member.display_name}\n"
        f"[>>] Status: DISCONNECTED\n"
        f"-----------------------------------------\n"
        f"STATUS: CONNECTION LOST\n"
        f"-----------------------------------------\n"
        f"```\n"
        f"> Até a próxima, {member.display_name}. Ou não.\n\n"
        f"```python\n"
        f"if member.left():\n"
        f"    print(\"Peteca diz: a sessão foi encerrada. Até a próxima.\")\n"
        f"```\n"
        f"```ini\n"
        f"-----------------------------------------\n"
        f"LRR://SESSION_CLOSED\n"
        f"-----------------------------------------\n"
        f"```\n"
        f">>> USER_ID=`\"{member.id}\"`"
    )
    await canal.send(mensagem)

@bot.event
async def on_ready():
    await bot.change_presence(status=discord.Status.idle, activity=discord.CustomActivity(name="✨ > !sobre "))
    await log_status(f"Peteca **v1.0** ONLINE! Latência: {round(bot.latency * 1000)}ms")
    print(f'✅ Peteca v1.0 Online como {bot.user}')

@bot.event
async def on_message(message):
    if message.author == bot.user: return

    await automod_check(message)

    await bot.process_commands(message)

# ================== RESPOSTAS ! E / ==================
async def responder(ctx, *args, **kwargs):
    """No "/" é preciso usar respond(), senão o Discord diz que o app não respondeu."""
    if isinstance(ctx, discord.ApplicationContext):
        return await ctx.respond(*args, **kwargs)
    return await ctx.send(*args, **kwargs)

# ================== COMANDOS DE MODERAÇÃO ==================
@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, motivo="Violação das regras do servidor."):
    await member.kick(reason=motivo)
    await log_status(f"👢 **KICK:** {member.name} (ID: {member.id}) por {ctx.author.name}. Motivo: {motivo}")
    await responder(ctx, f"✨ **{member.display_name}** foi removido do servidor. Motivo: {motivo}")

@bot.slash_command(name="kick", description="Expulsa um membro do servidor")
@commands.has_permissions(kick_members=True)
async def slash_kick(ctx: discord.ApplicationContext, membro: discord.Member, motivo: str = "Violação das regras do servidor."):
    await ctx.defer()
    await kick(ctx, membro, motivo=motivo)

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, motivo="Violação das regras do servidor."):
    await member.ban(reason=motivo)
    await log_status(f"⚖️ **BAN:** {member.name} (ID: {member.id}) por {ctx.author.name}. Motivo: {motivo}")
    await responder(ctx, f"⚖️ **{member.display_name}** foi banido. A ação foi registrada. Motivo: {motivo} {EMOJIS['rage']}")

@bot.slash_command(name="ban", description="Bane um membro permanentemente")
@commands.has_permissions(ban_members=True)
async def slash_ban(ctx: discord.ApplicationContext, membro: discord.Member, motivo: str = "Violação das regras do servidor."):
    await ctx.defer()
    await ban(ctx, membro, motivo=motivo)

@bot.command()
@commands.has_permissions(ban_members=True)
async def unban(ctx, user_id: int):
    try:
        usuario = await bot.fetch_user(user_id)
    except discord.NotFound:
        return await responder(ctx, "❌ Não achei nenhum usuário com esse ID.")

    try:
        await ctx.guild.unban(usuario, reason=f"Unban solicitado por {ctx.author.name}")
    except discord.NotFound:
        return await responder(ctx, "❌ Esse usuário não está banido neste servidor.")
    except discord.Forbidden:
        return await responder(ctx, f"❌ Não tenho permissão pra desbanir. {EMOJIS['rage']}")

    await log_status(f"♻️ **UNBAN:** {usuario} (ID: {usuario.id}) desbanido por {ctx.author.name}")
    await responder(ctx, f"♻️ **{usuario}** foi desbanido(a) e pode voltar pro servidor! {EMOJIS['aura']}")

@bot.slash_command(name="unban", description="Desbane um usuário pelo ID (Apenas ADM)")
@commands.has_permissions(ban_members=True)
async def slash_unban(ctx: discord.ApplicationContext, user_id: str):
    await ctx.defer()
    if not user_id.strip().isdigit():
        return await ctx.respond("❌ O ID precisa ter só números.")
    await unban(ctx, int(user_id))

@bot.command()
@commands.has_permissions(manage_messages=True)
async def clear(ctx, quantidade: int):
    if quantidade <= 0:
        return await responder(ctx, "Como vou devorar 0 mensagens? Ta bebendo água de ar condicionado?")
    slash = isinstance(ctx, discord.ApplicationContext)
    extra = 0 if slash else 1  # a própria mensagem "!clear"
    deleted = await ctx.channel.purge(limit=quantidade + extra)
    apagadas = len(deleted) - extra
    await log_status(f"🧹 **CLEAR:** {apagadas} mensagens limpas por {ctx.author.name} em #{ctx.channel.name}")
    opcoes = {} if slash else {"delete_after": 5}
    await responder(ctx, f"💬 Mensagens removidas. O canal está limpo. ({apagadas} apagadas)", **opcoes)

@bot.slash_command(name="clear", description="Limpa N mensagens do canal")
@commands.has_permissions(manage_messages=True)
async def slash_clear(ctx: discord.ApplicationContext, quantidade: int):
    await ctx.defer(ephemeral=True)  # só quem usou vê a confirmação
    await clear(ctx, quantidade)

@bot.command()
@commands.has_permissions(administrator=True)
async def automod(ctx):
    embed = discord.Embed(title="🛡️ AutoMod Peteca — Configurações", color=0xFF4444)
    embed.add_field(name="⏱️ Janela de tempo", value=f"`{AUTOMOD_JANELA_SEGUNDOS}` segundos", inline=True)
    embed.add_field(name="🔇 Mute após", value=f"`{AUTOMOD_MSGS_MUTE}` msgs no mesmo canal", inline=True)
    embed.add_field(name="👢 Kick após", value=f"`{AUTOMOD_CANAIS_KICK}` canais diferentes", inline=True)
    embed.add_field(name="⏳ Duração do mute", value=f"`{AUTOMOD_DURACAO_MUTE // 60}` minutos", inline=True)
    embed.set_footer(text="Edite as constantes AUTOMOD_* no código pra ajustar.")
    await responder(ctx, embed=embed)

@bot.slash_command(name="automod", description="Exibe configurações do AutoMod (Apenas ADM)")
@commands.has_permissions(administrator=True)
async def slash_automod(ctx: discord.ApplicationContext):
    await ctx.defer()
    await automod(ctx)

# ================== CONFIG DO SERVIDOR ==================
@bot.command()
@commands.has_permissions(administrator=True)
async def prefixo(ctx, novo: str = None):
    if not novo:
        return await responder(ctx, f"O prefixo atual é `{bot.command_prefix}`. Use `!prefixo [novo]` pra trocar.")
    if len(novo) > 5:
        return await responder(ctx, "Prefixo muito longo, choom. Máximo 5 caracteres.")
    bot.command_prefix = novo
    await log_status(f"🔧 **PREFIXO:** Trocado para `{novo}` por {ctx.author.name} em {ctx.guild.name}")
    await responder(ctx, f"✅ Prefixo updated para `{novo}` neste servidor!")

@bot.slash_command(name="prefixo", description="Muda o prefixo do bot (Apenas ADM)")
@commands.has_permissions(administrator=True)
async def slash_prefixo(ctx: discord.ApplicationContext, novo: str):
    await ctx.defer()
    await prefixo(ctx, novo)

@bot.command()
@commands.has_permissions(administrator=True)
async def setwelcome(ctx, canal: discord.TextChannel = None):
    canal = canal or ctx.channel
    config = carregar_config(ctx.guild.id)
    config["canal_boas_vindas"] = canal.id
    salvar_config(ctx.guild.id, config)
    await log_status(f"📌 **SETWELCOME:** Canal de boas-vindas de {ctx.guild.name} definido como #{canal.name} por {ctx.author.name}")
    await responder(ctx, f"✅ Canal de boas-vindas e saída definido como {canal.mention}!")

@bot.slash_command(name="setwelcome", description="Define o canal de boas-vindas deste servidor (Apenas ADM)")
@commands.has_permissions(administrator=True)
async def slash_setwelcome(ctx: discord.ApplicationContext, canal: discord.TextChannel = None):
    await ctx.defer()
    await setwelcome(ctx, canal)

@bot.command()
async def status(ctx):
    delta = datetime.now() - startup_time
    horas, resto = divmod(int(delta.total_seconds()), 3600)
    minutos, segundos = divmod(resto, 60)
    dias = delta.days
    horas = horas % 24

    latencia = round(bot.latency * 1000)
    embed = discord.Embed(title="📊 Status da Peteca", color=0x00FF00)
    embed.add_field(name="Tempo online", value=f"{dias}d {horas}h {minutos}m {segundos}s", inline=False)
    embed.add_field(name="Ping", value=f"{latencia}ms", inline=True)
    embed.add_field(name="Servidores", value=len(bot.guilds), inline=True)
    await responder(ctx, embed=embed)

@bot.slash_command(name="status", description="Status técnico do bot")
async def slash_status(ctx: discord.ApplicationContext):
    await ctx.defer()
    await status(ctx)

# ================== SOBRE ==================
@bot.command()
async def sobre(ctx):
    embed = discord.Embed(
        title="ℹ️ Sobre a Peteca",
        description=(
            "A **Peteca** é um bot de administração de servidores, "
            "criada por **@pabvv83** para o servidor **Biblioteca Ananse**.\n\n"
            "💬 discord.gg/DHGavQmwrv"
        ),
        color=0x7000FF
    )
    embed.set_footer(text="PTC://ABOUT")
    await responder(ctx, embed=embed)

@bot.slash_command(name="sobre", description="Mostra informações sobre a Peteca")
async def slash_sobre(ctx: discord.ApplicationContext):
    await ctx.defer()
    await sobre(ctx)

# ================== SERVIDOR & UTILITÁRIOS ==================
@bot.command()
async def serverinfo(ctx):
    g = ctx.guild
    total_membros = g.member_count
    bots = sum(1 for m in g.members if m.bot)
    humanos = total_membros - bots
    online = sum(1 for m in g.members if m.status != discord.Status.offline and not m.bot)
    criado_em = g.created_at.strftime("%d/%m/%Y")
    boost_level = g.premium_tier
    boosts = g.premium_subscription_count
    canais_texto = len(g.text_channels)
    canais_voz = len(g.voice_channels)
    cargos = len(g.roles) - 1

    embed = discord.Embed(title=f"🌆 {g.name}", color=0x7000FF)
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👤 Dono", value=g.owner.mention if g.owner else "N/A", inline=True)
    embed.add_field(name="🆔 ID", value=f"`{g.id}`", inline=True)
    embed.add_field(name="📅 Criado em", value=criado_em, inline=True)
    embed.add_field(name="👥 Membros", value=f"Total: **{total_membros}** | Humanos: **{humanos}** | Bots: **{bots}**", inline=False)
    embed.add_field(name="🟢 Online", value=f"**{online}** humanos agora", inline=True)
    embed.add_field(name="📢 Canais", value=f"💬 {canais_texto} texto | 🔊 {canais_voz} voz", inline=True)
    embed.add_field(name="🏷️ Cargos", value=f"**{cargos}**", inline=True)
    embed.add_field(name="🚀 Boost", value=f"Nível **{boost_level}** com **{boosts}** boosts", inline=True)
    embed.set_footer(text="LRR://SERVER_SCAN_COMPLETE")
    await responder(ctx, embed=embed)

@bot.slash_command(name="serverinfo", description="Informações detalhadas do servidor")
async def slash_serverinfo(ctx: discord.ApplicationContext):
    await ctx.defer()
    await serverinfo(ctx)

@bot.command()
async def userinfo(ctx, membro: discord.Member = None):
    membro = membro or ctx.author
    entrou_em = membro.joined_at.strftime("%d/%m/%Y às %H:%M") if membro.joined_at else "Desconhecido"
    criado_em = membro.created_at.strftime("%d/%m/%Y")
    eh_adm = membro.guild_permissions.administrator

    embed = discord.Embed(title=f"🪪 Ficha de {membro.display_name}", color=0x7000FF)
    embed.set_thumbnail(url=membro.display_avatar.url)
    embed.add_field(name="🆔 ID", value=f"`{membro.id}`", inline=True)
    embed.add_field(name="🤖 Bot?", value="Sim" if membro.bot else "Não", inline=True)
    embed.add_field(name="🛡️ Adm", value="Sim" if eh_adm else "Não", inline=True)
    embed.add_field(name="📅 Conta criada em", value=criado_em, inline=True)
    embed.add_field(name="➡️ Entrou no servidor em", value=entrou_em, inline=True)
    embed.set_footer(text="LRR://USER_SCAN_COMPLETE")
    await responder(ctx, embed=embed)

@bot.slash_command(name="userinfo", description="Mostra informações detalhadas de um usuário")
async def slash_userinfo(ctx: discord.ApplicationContext, membro: discord.Member = None):
    await ctx.defer()
    await userinfo(ctx, membro)

@bot.command()
async def avatar(ctx, membro: discord.Member = None):
    membro = membro or ctx.author
    embed = discord.Embed(title=f"🖼️ Avatar de {membro.display_name}", color=0x7000FF)
    embed.set_image(url=membro.display_avatar.url)
    embed.set_footer(text=f"ID: {membro.id}")
    await responder(ctx, embed=embed)

@bot.slash_command(name="avatar", description="Mostra o avatar de um usuário em tamanho cheio")
async def slash_avatar(ctx: discord.ApplicationContext, membro: discord.Member = None):
    await ctx.defer()
    await avatar(ctx, membro)

# ================== DIVERSÃO ==================
@bot.command()
async def aura(ctx, alvo: discord.Member = None):
    alvo = alvo or ctx.author
    valor = random.randint(0, 100)

    intro = f"{EMOJIS['think']} A Peteca mede sua aura... e não gostou do resultado.\n"

    if valor == 100:
        msg = f"{intro}{EMOJIS['aura']} **{alvo.mention}** — surpreendentemente, nem ela esperava isso.\n> `AURA: {valor}%` — LENDÁRIO."
    elif valor >= 75:
        msg = f"{intro}{EMOJIS['aura']} **{alvo.mention}** — aceitável. Por enquanto.\n> `AURA: {valor}%`"
    elif valor >= 50:
        msg = f"{intro}**{alvo.mention}** sobreviveu à análise. Mal.\n> `AURA: {valor}%`"
    elif valor >= 25:
        msg = f"{intro}**{alvo.mention}** está sendo observado(a) com pena.\n> `AURA: {valor}%` {EMOJIS['laugh']}"
    elif valor == 0:
        msg = f"{intro}{EMOJIS['rage']} **{alvo.mention}** — a Peteca só balançou a cabeça e anotou o nome.\n> `AURA: {valor}%` — CRÍTICO."
    else:
        msg = f"{intro}**{alvo.mention}** — decepcionante, mas previsível.\n> `AURA: {valor}%` {EMOJIS['rage']}"

    await responder(ctx, msg)

@bot.slash_command(name="aura", description="Rola a aura de alguém (0% a 100%)")
async def slash_aura(ctx: discord.ApplicationContext, alvo: discord.Member = None):
    await ctx.defer()
    await aura(ctx, alvo)

# ---------- ROLAGEM DE DADOS ----------
DADOS = (2, 4, 6, 8, 10, 12, 20, 100)
MAX_DADOS = 20
DADOS_CRITICOS = (20, 100)  # 1 é falha, o maior número é acerto
USO_ROLL = (
    "Use `!roll [quantidade]d[lados] [modificador]`. Ex.: `!roll 2d20 +4` ou `!roll d20 V+3`.\n"
    f"Dados: {', '.join(f'd{d}' for d in DADOS)} (até {MAX_DADOS} por vez)."
)
PADRAO_DADO = re.compile(r"(\d{0,3})D(\d{1,3})")
# Aceita: V, D, +X, -X, V+X, D-X... mas nunca dois bônus (+X-X) nem VD.
PADRAO_MOD = re.compile(r"(?:(?P<tipo>[VD])(?P<bonus>[+-]\d{1,3})?|(?P<bonus2>[+-]\d{1,3})(?P<tipo2>[VD])?)?")


def aviso_critico(lados: int, valores: list) -> str:
    """Aviso de crítico para rolagens com vários dados ou com vantagem/desvantagem."""
    if lados not in DADOS_CRITICOS:
        return ""
    aviso = " Acerto crítico!" if lados in valores else ""
    if 1 in valores:
        aviso += " Falha crítica!"
    return aviso


def rolar(dado: str, modificador: str = "") -> str:
    """Devolve o texto da rolagem. Levanta ValueError se o pedido for inválido."""
    pedido = PADRAO_DADO.fullmatch(dado.strip().upper())
    if not pedido:
        raise ValueError(USO_ROLL)
    quantidade, lados = int(pedido[1] or 1), int(pedido[2])
    if lados not in DADOS or not 1 <= quantidade <= MAX_DADOS:
        raise ValueError(USO_ROLL)

    texto_mod = modificador.upper().replace(" ", "")
    if texto_mod == "NORMAL":
        texto_mod = ""
    mod = PADRAO_MOD.fullmatch(texto_mod)
    if not mod:
        raise ValueError("Modificador inválido. Use `normal`, `V`, `D`, `+X`, `-X` ou algo como `V+3`.")
    tipo = mod["tipo"] or mod["tipo2"]
    bonus = int(mod["bonus"] or mod["bonus2"] or 0)
    sinal = f"{bonus:+d}" if bonus else ""

    if tipo:
        if quantidade > 2:
            raise ValueError("Vantagem e desvantagem usam sempre dois dados: use `d20 V` ou `d20 D`.")
        a, b = random.randint(1, lados), random.randint(1, lados)
        escolhido = max(a, b) if tipo == "V" else min(a, b)
        nome = "Vantagem" if tipo == "V" else "Desvantagem"
        if sinal:
            nome += f" {sinal}"
        texto = f"D{lados} ({nome}): {a} e {b}! (Resultado: {escolhido + bonus})"
        return texto + aviso_critico(lados, [escolhido])

    valores = [random.randint(1, lados) for _ in range(quantidade)]
    marca = f" ({sinal})" if sinal else ""
    if quantidade > 1:
        lista = ", ".join(map(str, valores))
        return f"{quantidade}D{lados}{marca}: {lista} ({sum(valores)}{sinal})" + aviso_critico(lados, valores)

    valor = valores[0]
    texto = f"1D{lados}{marca} deu {valor}"
    critico = lados in DADOS_CRITICOS and valor in (1, lados)
    if critico:
        texto += " foi um acerto crítico!" if valor == lados else " foi uma falha crítica!"
    else:
        texto += "."
    if bonus:
        texto += f" (Resultado: {valor + bonus})"
    return texto


@bot.command(name="roll")
async def roll(ctx, dado: str = None, *, modificador: str = ""):
    if not dado:
        return await ctx.send(USO_ROLL)
    try:
        await ctx.send(rolar(dado, modificador))
    except ValueError as erro:
        await ctx.send(str(erro))


@bot.slash_command(name="roll", description="Rola dados, com bônus, vantagem ou desvantagem")
@discord.option("dado", str, description="Qual dado rolar", choices=[f"d{d}" for d in DADOS], required=True)
@discord.option("quantidade", int, description="Quantos dados (padrão: 1)", min_value=1, max_value=MAX_DADOS, required=False, default=1)
@discord.option("modificador", str, description="normal, V, D, +X, -X ou V+X", required=False, default="normal")
async def slash_roll(ctx: discord.ApplicationContext, dado: str, quantidade: int, modificador: str):
    try:
        await ctx.respond(rolar(f"{quantidade}{dado}", modificador))
    except ValueError as erro:
        await ctx.respond(str(erro), ephemeral=True)

# ================== AJUDA ==================
def montar_ajuda():
    embed = discord.Embed(title="🤖 Central de Comando Peteca", color=0x7000FF)
    embed.add_field(name="🛡️ Moderação", value="`!kick`, `!ban`, `!unban [ID]`, `!clear [N]`, `!automod` (ADM)", inline=False)
    embed.add_field(name="⚙️ Config", value="`!prefixo` (ADM), `!setwelcome` (ADM), `!reacao` (ADM) — cargos por reação", inline=False)
    embed.add_field(name="🌆 Servidor", value="`!serverinfo`, `!userinfo [@user]`, `!avatar`", inline=True)
    embed.add_field(name="🎲 Diversão", value="`!aura [@user]`, `!roll`", inline=True)
    embed.add_field(name="ℹ️ Outros", value="`!sobre`, `!status` — ping, tempo online e servidores", inline=True)
    embed.add_field(name="🎲 Como usar o !roll", value=(
        "`!roll 2d20 +4`: quantidade, dado e modificador (opcional)\n"
        "Dados: d2, d4, d6, d8, d10, d12, d20, d100\n"
        "Modificadores: `normal`, `V`, `D`, `+X`, `-X` ou `V+X`\n"
        "`V` (vantagem): rola dois e fica o maior\n"
        "`D` (desvantagem): rola dois e fica o menor\\n"
        "Crítico só no d20 e d100: 1 é falha, o maior número é acerto"
    ), inline=False)
    embed.set_footer(text="Peteca — Todos os comandos disponíveis também como /slash")
    return embed

@bot.command(name="ajuda")
async def ajuda(ctx):
    await ctx.send(embed=montar_ajuda())

@bot.slash_command(name="ajuda", description="Painel de ajuda completo")
async def slash_ajuda(ctx: discord.ApplicationContext):
    # respond() confirma a interação; só send() deixaria o /ajuda "sem resposta".
    await ctx.respond(embed=montar_ajuda())

# ================== CARGOS POR REAÇÃO ==================
ARQUIVO_REACOES = os.getenv("REACTION_ROLES_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "reaction_roles.json"
)
LIMITE_PARES = 20



def carregar_reaction_roles():
    try:
        with open(ARQUIVO_REACOES, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except FileNotFoundError:
        return {}
    # Uma configuração danificada precisa de reparo, para preservar os dados.
    if not isinstance(dados, dict):
        raise ValueError("reaction_roles.json precisa conter um objeto JSON.")
    for chave, item in dados.items():
        if not (isinstance(item, dict) and chave == str(item.get("message_id"))
                and all(type(item.get(k)) is int and item[k] > 0
                        for k in ("message_id", "channel_id", "guild_id"))
                and isinstance(item.get("pares"), dict)
                and all(type(v) is int and v > 0 for v in item["pares"].values())):
            raise ValueError(f"Configuração de reação inválida na mensagem {chave}.")
    return dados


try:
    registros_reacao = carregar_reaction_roles()
except (ValueError, OSError) as erro:
    print(f"[reacao] Recurso suspenso. Corrija o arquivo e reinicie: {erro}")
    registros_reacao = None


def salvar_reaction_roles(novos):
    # Um processo, um event loop. Não há await entre a cópia e a substituição.
    temporario = ARQUIVO_REACOES + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(novos, arquivo, ensure_ascii=False, indent=2)
        arquivo.flush()
        os.fsync(arquivo.fileno())
    os.replace(temporario, ARQUIVO_REACOES)
    registros_reacao.clear()
    registros_reacao.update(novos)


def chave_reacao(emoji):
    if emoji.id:
        return f"id:{emoji.id}"
    return emoji.name.replace("\ufe0f", "")


def interpretar_reacao(texto, guild):
    texto = texto.strip()
    if texto in EMOJIS_REACAO_UNICODE:
        return discord.PartialEmoji(name=texto)
    parcial = discord.PartialEmoji.from_str(texto)
    emoji = guild.get_emoji(parcial.id) if parcial.id else None
    if emoji and texto == str(emoji) and emoji.is_usable():
        return discord.PartialEmoji.from_str(str(emoji))
    raise ValueError("Use um único emoji Unicode ou copie <:nome:id> ou <a:nome:id> deste servidor.")


def validar_cargo_reacao(guild, administrador, cargo):
    if not cargo or cargo.is_default() or cargo.managed:
        raise ValueError("Escolha um cargo existente que possa ser atribuído manualmente.")
    if not guild.me.guild_permissions.manage_roles or cargo >= guild.me.top_role:
        raise ValueError("O bot precisa de Gerenciar cargos e de um cargo acima do escolhido.")
    if administrador.id != guild.owner_id and cargo >= administrador.top_role:
        raise ValueError("Escolha um cargo abaixo do seu cargo mais alto.")


def validar_destino_reacao(canal, admin):
    if not isinstance(canal, discord.TextChannel):
        raise ValueError("Escolha um canal de texto disponível.")
    if not canal.permissions_for(admin).view_channel:
        raise ValueError("Você precisa ter acesso ao canal escolhido.")
    perm = canal.permissions_for(canal.guild.me)
    if not (perm.view_channel and perm.send_messages and perm.add_reactions and perm.read_message_history):
        raise ValueError("No canal, o bot precisa ver, enviar, adicionar reações e ler o histórico.")


class EntradaReacao(discord.ui.Modal):
    def __init__(self, painel, abertura, cargo_id=None):
        self.painel = painel
        self.abertura = abertura
        self.cargo_id = cargo_id
        super().__init__(title="Adicionar par" if cargo_id else "Conteúdo da mensagem", timeout=300)
        self.campo = discord.ui.InputText(
            label="Emoji" if cargo_id else "Mensagem",
            style=discord.InputTextStyle.short if cargo_id else discord.InputTextStyle.long,
            value=None if cargo_id else (painel.texto or None),
            max_length=100 if cargo_id else 2000,
        )
        self.add_item(self.campo)

    async def callback(self, interacao):
        painel = self.painel
        if not await painel.interaction_check(interacao):
            return
        try:
            valor = self.campo.value.strip()
            if self.cargo_id:
                cargo = interacao.guild.get_role(self.cargo_id)
                validar_cargo_reacao(interacao.guild, interacao.user, cargo)
                emoji = interpretar_reacao(valor, interacao.guild)
                chave = chave_reacao(emoji)
                if chave in painel.pares or cargo.id in [v[1] for v in painel.pares.values()]:
                    raise ValueError("Esse emoji ou cargo já está na lista. Remova o par para trocá-lo.")
                if len(painel.pares) >= LIMITE_PARES:
                    raise ValueError("O painel já tem 20 pares.")
                painel.pares[chave] = (emoji, cargo.id)
                painel.cargo_id = None
            else:
                if not valor:
                    raise ValueError("Escreva uma mensagem antes de salvar.")
                painel.texto = valor
        except ValueError as erro:
            return await interacao.response.send_message(str(erro), ephemeral=True)
        await painel.atualizar(interacao)

    async def on_timeout(self):
        if not self.painel.is_finished() and not self.painel.ocupado:
            try:
                await self.abertura.followup.send("O formulário expirou. Abra-o novamente no painel.", ephemeral=True)
            except discord.HTTPException:
                pass


class PainelReacao(discord.ui.View):
    def __init__(self, autor_id):
        super().__init__(timeout=300)
        self.autor_id = autor_id
        self.canal_id = self.cargo_id = self.mensagem = None
        self.texto = ""
        self.pares = {}
        self.ocupado = False
        self.montar()

    def menu(self, tipo, dica, linha, acao, **kwargs):
        menu = discord.ui.Select(select_type=tipo, placeholder=dica, row=linha, **kwargs)
        menu.callback = acao
        self.add_item(menu)

    def botao(self, nome, acao, *, desativado=False, confirmar=False):
        botao = discord.ui.Button(label=nome, row=3, disabled=desativado,
                                  style=discord.ButtonStyle.success if confirmar else discord.ButtonStyle.secondary)
        botao.callback = acao
        self.add_item(botao)

    def montar(self):
        self.clear_items()
        self.menu(discord.ComponentType.channel_select, "Canal de destino", 0, self.canal,
                  channel_types=[discord.ChannelType.text])
        self.menu(discord.ComponentType.role_select, "Cargo para o próximo par", 1, self.cargo)
        if self.pares:
            opcoes = [discord.SelectOption(label=f"{emoji} → cargo {cargo}", value=chave)
                      for chave, (emoji, cargo) in self.pares.items()]
            self.menu(discord.ComponentType.string_select, "Remover um par", 2, self.remover, options=opcoes)
        self.botao("Editar mensagem", self.editar)
        self.botao("Adicionar par", self.adicionar, desativado=not self.cargo_id or len(self.pares) >= LIMITE_PARES)
        self.botao("Confirmar e enviar", self.confirmar, confirmar=True,
                   desativado=not (self.canal_id and self.texto and self.pares))

    def resumo(self):
        pares = [f"{emoji} → <@&{cargo}>" for emoji, cargo in self.pares.values()]
        destino = f"<#{self.canal_id}>" if self.canal_id else "Escolha um canal."
        cargo = f"<@&{self.cargo_id}>" if self.cargo_id else "Escolha um cargo e clique em Adicionar par."
        embed = discord.Embed(title="Configurar cargos por reação", description=self.texto or "Use Editar mensagem.")
        embed.add_field(name="Destino", value=destino)
        embed.add_field(name="Próximo par", value=cargo)
        grupos = [pares[i:i + 8] for i in range(0, len(pares), 8)] or [[]]
        for i, grupo in enumerate(grupos):
            nome = f"Pares ({len(pares)}/20)" if i == 0 else "Mais pares"
            embed.add_field(name=nome, value="\n".join(grupo) or "Nenhum.", inline=False)
        return embed

    async def interaction_check(self, interacao):
        if (interacao.guild and interacao.user.id == self.autor_id
                and interacao.user.guild_permissions.administrator and not self.is_finished() and not self.ocupado):
            return True
        await interacao.response.send_message("Este painel requer o administrador que o abriu e uma sessão ativa.", ephemeral=True)
        return False

    async def atualizar(self, interacao):
        self.montar()
        await interacao.response.edit_message(embed=self.resumo(), view=self)

    async def canal(self, interacao):
        canal_id = int(interacao.data["values"][0])
        try:
            validar_destino_reacao(interacao.guild.get_channel(canal_id), interacao.user)
        except ValueError as erro:
            return await interacao.response.send_message(str(erro), ephemeral=True)
        self.canal_id = canal_id
        await self.atualizar(interacao)

    async def cargo(self, interacao):
        cargo_id = int(interacao.data["values"][0])
        try:
            validar_cargo_reacao(interacao.guild, interacao.user, interacao.guild.get_role(cargo_id))
        except ValueError as erro:
            return await interacao.response.send_message(str(erro), ephemeral=True)
        self.cargo_id = cargo_id
        await self.atualizar(interacao)

    async def editar(self, interacao):
        await interacao.response.send_modal(EntradaReacao(self, interacao))

    async def adicionar(self, interacao):
        if not self.cargo_id:
            return await interacao.response.send_message("Escolha o cargo primeiro.", ephemeral=True)
        await interacao.response.send_modal(EntradaReacao(self, interacao, self.cargo_id))

    async def remover(self, interacao):
        self.pares.pop(interacao.data["values"][0], None)
        await self.atualizar(interacao)

    async def on_timeout(self):
        if self.mensagem and not self.ocupado:
            try:
                await self.mensagem.edit(content="Painel expirado. Use /reacao para recomeçar.", embed=None, view=None)
            except discord.HTTPException:
                pass

    async def confirmar(self, interacao):
        if self.ocupado or self.is_finished():
            return await interacao.response.send_message("Esta publicação já foi iniciada.", ephemeral=True)
        self.ocupado = True
        publicada = None
        try:
            await interacao.response.defer()
            guild = interacao.guild
            canal = guild.get_channel(self.canal_id)
            validar_destino_reacao(canal, interacao.user)
            if not self.texto or not self.pares:
                raise ValueError("Defina a mensagem e adicione pelo menos um par.")
            for emoji, cargo_id in self.pares.values():
                validar_cargo_reacao(guild, interacao.user, guild.get_role(cargo_id))
                if emoji.id:
                    interpretar_reacao(str(emoji), guild)
            publicada = await canal.send(self.texto, allowed_mentions=discord.AllowedMentions.none())
            chave = str(publicada.id)
            publicacoes_pendentes[chave] = asyncio.Event()
            for emoji, _ in self.pares.values():
                await publicada.add_reaction(emoji if emoji.id else emoji.name)
            item = dict(message_id=publicada.id, channel_id=canal.id, guild_id=guild.id,
                        pares={k: v[1] for k, v in self.pares.items()})
            salvar_reaction_roles({**registros_reacao, chave: item})
        except (discord.HTTPException, OSError, ValueError) as erro:
            aviso = f"Falha ao publicar: {erro}"
            if publicada:
                try:
                    await publicada.delete()
                except discord.NotFound:
                    pass
                except discord.HTTPException:
                    aviso += f" Apague a mensagem parcial: {publicada.jump_url}"
            await interacao.followup.send(aviso[:1900], ephemeral=True)
        else:
            self.stop()
            await interacao.edit_original_response(content=f"Publicado: {publicada.jump_url}", embed=None, view=None)
        finally:
            if publicada:
                publicacoes_pendentes.pop(str(publicada.id)).set()
            self.ocupado = False


publicacoes_pendentes = {}
# Eventos seguidos do mesmo membro aguardam a operação de cargo anterior.
travas_reacao = [asyncio.Lock() for _ in range(64)]


async def abrir_painel_reacao(ctx, slash):
    if not ctx.guild or not ctx.author.guild_permissions.administrator:
        aviso = "Somente administradores podem abrir este painel em um servidor."
    elif registros_reacao is None:
        aviso = "Configuração indisponível. Confira o arquivo JSON e o log do bot."
    else:
        aviso = None
    if aviso:
        if slash:
            return await ctx.respond(aviso, ephemeral=True)
        return await ctx.send(aviso)
    painel = PainelReacao(ctx.author.id)
    if slash:
        await ctx.respond(embed=painel.resumo(), view=painel, ephemeral=True)
        painel.mensagem = await ctx.interaction.original_response()
    else:
        painel.mensagem = await ctx.send(embed=painel.resumo(), view=painel)


@bot.slash_command(name="reacao", description="Configura uma mensagem de cargos por reação")
@discord.default_permissions(administrator=True)
async def slash_reacao(ctx: discord.ApplicationContext):
    await abrir_painel_reacao(ctx, True)


@bot.command(name="reacao")
async def comando_reacao(ctx):
    await abrir_painel_reacao(ctx, False)


async def aplicar_reacao(payload, adicionar):
    chave = str(payload.message_id)
    if not payload.guild_id or not bot.user or payload.user_id == bot.user.id:
        return
    pendente = publicacoes_pendentes.get(chave)
    if pendente:
        await pendente.wait()
    item = (registros_reacao or {}).get(chave)
    if not item or (payload.guild_id, payload.channel_id) != (item["guild_id"], item["channel_id"]):
        return
    guild = bot.get_guild(payload.guild_id)
    cargo_id = item["pares"].get(chave_reacao(payload.emoji))
    cargo = guild.get_role(cargo_id) if guild and cargo_id else None
    if not cargo:
        return
    if cargo.managed or cargo.is_default() or cargo >= guild.me.top_role or not guild.me.guild_permissions.manage_roles:
        print(f"[reacao] Confira Gerenciar cargos e a hierarquia do cargo {cargo.id}.")
        return
    async with travas_reacao[payload.user_id % len(travas_reacao)]:
        try:
            membro = getattr(payload, "member", None) or guild.get_member(payload.user_id)
            if membro is None:
                membro = await guild.fetch_member(payload.user_id)
            if membro.bot:
                return
            # Operações individuais/idempotentes não dependem do cache de cargos do membro.
            operacao = membro.add_roles if adicionar else membro.remove_roles
            await operacao(cargo, reason=f"Reação na mensagem {chave}")
        except discord.NotFound:
            pass  # O membro saiu ou o cargo foi excluído.
        except discord.HTTPException as erro:
            print(f"[reacao] Mensagem {chave}, membro {payload.user_id}, cargo {cargo.id}: {erro}")


@bot.listen()
async def on_raw_reaction_add(payload):
    await aplicar_reacao(payload, True)


@bot.listen()
async def on_raw_reaction_remove(payload):
    await aplicar_reacao(payload, False)


async def limpar_reacoes_apagadas(ids):
    chaves = {str(i) for i in ids}
    for chave in chaves:
        pendente = publicacoes_pendentes.get(chave)
        if pendente:
            await pendente.wait()
    if registros_reacao and chaves.intersection(registros_reacao):
        try:
            salvar_reaction_roles({k: v for k, v in registros_reacao.items() if k not in chaves})
        except OSError as erro:
            print(f"[reacao] Falha ao limpar mensagens apagadas: {erro}")


@bot.listen()
async def on_raw_message_delete(payload):
    await limpar_reacoes_apagadas([payload.message_id])


@bot.listen()
async def on_raw_bulk_message_delete(payload):
    await limpar_reacoes_apagadas(payload.message_ids)

@bot.listen()
async def on_guild_channel_delete(canal):
    ids = [k for k, item in (registros_reacao or {}).items() if item["channel_id"] == canal.id]
    await limpar_reacoes_apagadas(ids)


# Lista de sequências Unicode 15.1 (emoji-test.txt). Inclui tons de pele e sequências ZWJ.
# © 2023 Unicode, Inc. Licença: https://www.unicode.org/license.txt
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of the Unicode data files and any associated documentation (the "Data Files")
# or Unicode software and any associated documentation (the "Software") to deal
# in the Data Files or Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, and/or sell copies
# of the Data Files or Software, and to permit persons to whom the Data Files
# or Software are furnished to do so, provided that (a) the above copyright notice(s)
# and this permission notice appear with all copies of the Data Files or Software,
# (b) both the above copyright notice(s) and this permission notice appear
# in associated documentation, and (c) there is clear notice in each modified
# Data File or in the Software as well as in the documentation associated with
# the Data File(s) or Software that the data or software has been modified.
# 
# THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF THIRD PARTY RIGHTS.
# IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE BE LIABLE
# FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES, OR ANY DAMAGES
# WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF
# CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION
# WITH THE USE OR PERFORMANCE OF THE DATA FILES OR SOFTWARE.
# 
# Except as contained in this notice, the name of a copyright holder shall not be used
# in advertising or otherwise to promote the sale, use or other dealings in these
# Data Files or Software without prior written authorization of the copyright holder.
EMOJIS_REACAO_UNICODE = frozenset("""
😀 😃 😄 😁 😆 😅 🤣 😂 🙂 🙃 🫠 😉 😊 😇 🥰 😍 🤩 😘 😗 ☺️ ☺ 😚 😙 🥲 😋 😛 😜 🤪 😝 🤑
🤗 🤭 🫢 🫣 🤫 🤔 🫡 🤐 🤨 😐 😑 😶 🫥 😶‍🌫️ 😶‍🌫 😏 😒 🙄 😬 😮‍💨 🤥 🫨 🙂‍↔️ 🙂‍↔ 🙂‍↕️ 🙂‍↕ 😌 😔 😪 🤤
😴 😷 🤒 🤕 🤢 🤮 🤧 🥵 🥶 🥴 😵 😵‍💫 🤯 🤠 🥳 🥸 😎 🤓 🧐 😕 🫤 😟 🙁 ☹️ ☹ 😮 😯 😲 😳 🥺
🥹 😦 😧 😨 😰 😥 😢 😭 😱 😖 😣 😞 😓 😩 😫 🥱 😤 😡 😠 🤬 😈 👿 💀 ☠️ ☠ 💩 🤡 👹 👺 👻
👽 👾 🤖 😺 😸 😹 😻 😼 😽 🙀 😿 😾 🙈 🙉 🙊 💌 💘 💝 💖 💗 💓 💞 💕 💟 ❣️ ❣ 💔 ❤️‍🔥 ❤‍🔥 ❤️‍🩹
❤‍🩹 ❤️ ❤ 🩷 🧡 💛 💚 💙 🩵 💜 🤎 🖤 🩶 🤍 💋 💯 💢 💥 💫 💦 💨 🕳️ 🕳 💬 👁️‍🗨️ 👁‍🗨️ 👁️‍🗨 👁‍🗨 🗨️ 🗨
🗯️ 🗯 💭 💤 👋 👋🏻 👋🏼 👋🏽 👋🏾 👋🏿 🤚 🤚🏻 🤚🏼 🤚🏽 🤚🏾 🤚🏿 🖐️ 🖐 🖐🏻 🖐🏼 🖐🏽 🖐🏾 🖐🏿 ✋ ✋🏻 ✋🏼 ✋🏽 ✋🏾 ✋🏿 🖖
🖖🏻 🖖🏼 🖖🏽 🖖🏾 🖖🏿 🫱 🫱🏻 🫱🏼 🫱🏽 🫱🏾 🫱🏿 🫲 🫲🏻 🫲🏼 🫲🏽 🫲🏾 🫲🏿 🫳 🫳🏻 🫳🏼 🫳🏽 🫳🏾 🫳🏿 🫴 🫴🏻 🫴🏼 🫴🏽 🫴🏾 🫴🏿 🫷
🫷🏻 🫷🏼 🫷🏽 🫷🏾 🫷🏿 🫸 🫸🏻 🫸🏼 🫸🏽 🫸🏾 🫸🏿 👌 👌🏻 👌🏼 👌🏽 👌🏾 👌🏿 🤌 🤌🏻 🤌🏼 🤌🏽 🤌🏾 🤌🏿 🤏 🤏🏻 🤏🏼 🤏🏽 🤏🏾 🤏🏿 ✌️
✌ ✌🏻 ✌🏼 ✌🏽 ✌🏾 ✌🏿 🤞 🤞🏻 🤞🏼 🤞🏽 🤞🏾 🤞🏿 🫰 🫰🏻 🫰🏼 🫰🏽 🫰🏾 🫰🏿 🤟 🤟🏻 🤟🏼 🤟🏽 🤟🏾 🤟🏿 🤘 🤘🏻 🤘🏼 🤘🏽 🤘🏾 🤘🏿
🤙 🤙🏻 🤙🏼 🤙🏽 🤙🏾 🤙🏿 👈 👈🏻 👈🏼 👈🏽 👈🏾 👈🏿 👉 👉🏻 👉🏼 👉🏽 👉🏾 👉🏿 👆 👆🏻 👆🏼 👆🏽 👆🏾 👆🏿 🖕 🖕🏻 🖕🏼 🖕🏽 🖕🏾 🖕🏿
👇 👇🏻 👇🏼 👇🏽 👇🏾 👇🏿 ☝️ ☝ ☝🏻 ☝🏼 ☝🏽 ☝🏾 ☝🏿 🫵 🫵🏻 🫵🏼 🫵🏽 🫵🏾 🫵🏿 👍 👍🏻 👍🏼 👍🏽 👍🏾 👍🏿 👎 👎🏻 👎🏼 👎🏽 👎🏾
👎🏿 ✊ ✊🏻 ✊🏼 ✊🏽 ✊🏾 ✊🏿 👊 👊🏻 👊🏼 👊🏽 👊🏾 👊🏿 🤛 🤛🏻 🤛🏼 🤛🏽 🤛🏾 🤛🏿 🤜 🤜🏻 🤜🏼 🤜🏽 🤜🏾 🤜🏿 👏 👏🏻 👏🏼 👏🏽 👏🏾
👏🏿 🙌 🙌🏻 🙌🏼 🙌🏽 🙌🏾 🙌🏿 🫶 🫶🏻 🫶🏼 🫶🏽 🫶🏾 🫶🏿 👐 👐🏻 👐🏼 👐🏽 👐🏾 👐🏿 🤲 🤲🏻 🤲🏼 🤲🏽 🤲🏾 🤲🏿 🤝 🤝🏻 🤝🏼 🤝🏽 🤝🏾
🤝🏿 🫱🏻‍🫲🏼 🫱🏻‍🫲🏽 🫱🏻‍🫲🏾 🫱🏻‍🫲🏿 🫱🏼‍🫲🏻 🫱🏼‍🫲🏽 🫱🏼‍🫲🏾 🫱🏼‍🫲🏿 🫱🏽‍🫲🏻 🫱🏽‍🫲🏼 🫱🏽‍🫲🏾 🫱🏽‍🫲🏿 🫱🏾‍🫲🏻 🫱🏾‍🫲🏼 🫱🏾‍🫲🏽 🫱🏾‍🫲🏿 🫱🏿‍🫲🏻 🫱🏿‍🫲🏼 🫱🏿‍🫲🏽 🫱🏿‍🫲🏾 🙏 🙏🏻 🙏🏼 🙏🏽 🙏🏾 🙏🏿 ✍️ ✍ ✍🏻
✍🏼 ✍🏽 ✍🏾 ✍🏿 💅 💅🏻 💅🏼 💅🏽 💅🏾 💅🏿 🤳 🤳🏻 🤳🏼 🤳🏽 🤳🏾 🤳🏿 💪 💪🏻 💪🏼 💪🏽 💪🏾 💪🏿 🦾 🦿 🦵 🦵🏻 🦵🏼 🦵🏽 🦵🏾 🦵🏿
🦶 🦶🏻 🦶🏼 🦶🏽 🦶🏾 🦶🏿 👂 👂🏻 👂🏼 👂🏽 👂🏾 👂🏿 🦻 🦻🏻 🦻🏼 🦻🏽 🦻🏾 🦻🏿 👃 👃🏻 👃🏼 👃🏽 👃🏾 👃🏿 🧠 🫀 🫁 🦷 🦴 👀
👁️ 👁 👅 👄 🫦 👶 👶🏻 👶🏼 👶🏽 👶🏾 👶🏿 🧒 🧒🏻 🧒🏼 🧒🏽 🧒🏾 🧒🏿 👦 👦🏻 👦🏼 👦🏽 👦🏾 👦🏿 👧 👧🏻 👧🏼 👧🏽 👧🏾 👧🏿 🧑
🧑🏻 🧑🏼 🧑🏽 🧑🏾 🧑🏿 👱 👱🏻 👱🏼 👱🏽 👱🏾 👱🏿 👨 👨🏻 👨🏼 👨🏽 👨🏾 👨🏿 🧔 🧔🏻 🧔🏼 🧔🏽 🧔🏾 🧔🏿 🧔‍♂️ 🧔‍♂ 🧔🏻‍♂️ 🧔🏻‍♂ 🧔🏼‍♂️ 🧔🏼‍♂ 🧔🏽‍♂️
🧔🏽‍♂ 🧔🏾‍♂️ 🧔🏾‍♂ 🧔🏿‍♂️ 🧔🏿‍♂ 🧔‍♀️ 🧔‍♀ 🧔🏻‍♀️ 🧔🏻‍♀ 🧔🏼‍♀️ 🧔🏼‍♀ 🧔🏽‍♀️ 🧔🏽‍♀ 🧔🏾‍♀️ 🧔🏾‍♀ 🧔🏿‍♀️ 🧔🏿‍♀ 👨‍🦰 👨🏻‍🦰 👨🏼‍🦰 👨🏽‍🦰 👨🏾‍🦰 👨🏿‍🦰 👨‍🦱 👨🏻‍🦱 👨🏼‍🦱 👨🏽‍🦱 👨🏾‍🦱 👨🏿‍🦱 👨‍🦳
👨🏻‍🦳 👨🏼‍🦳 👨🏽‍🦳 👨🏾‍🦳 👨🏿‍🦳 👨‍🦲 👨🏻‍🦲 👨🏼‍🦲 👨🏽‍🦲 👨🏾‍🦲 👨🏿‍🦲 👩 👩🏻 👩🏼 👩🏽 👩🏾 👩🏿 👩‍🦰 👩🏻‍🦰 👩🏼‍🦰 👩🏽‍🦰 👩🏾‍🦰 👩🏿‍🦰 🧑‍🦰 🧑🏻‍🦰 🧑🏼‍🦰 🧑🏽‍🦰 🧑🏾‍🦰 🧑🏿‍🦰 👩‍🦱
👩🏻‍🦱 👩🏼‍🦱 👩🏽‍🦱 👩🏾‍🦱 👩🏿‍🦱 🧑‍🦱 🧑🏻‍🦱 🧑🏼‍🦱 🧑🏽‍🦱 🧑🏾‍🦱 🧑🏿‍🦱 👩‍🦳 👩🏻‍🦳 👩🏼‍🦳 👩🏽‍🦳 👩🏾‍🦳 👩🏿‍🦳 🧑‍🦳 🧑🏻‍🦳 🧑🏼‍🦳 🧑🏽‍🦳 🧑🏾‍🦳 🧑🏿‍🦳 👩‍🦲 👩🏻‍🦲 👩🏼‍🦲 👩🏽‍🦲 👩🏾‍🦲 👩🏿‍🦲 🧑‍🦲
🧑🏻‍🦲 🧑🏼‍🦲 🧑🏽‍🦲 🧑🏾‍🦲 🧑🏿‍🦲 👱‍♀️ 👱‍♀ 👱🏻‍♀️ 👱🏻‍♀ 👱🏼‍♀️ 👱🏼‍♀ 👱🏽‍♀️ 👱🏽‍♀ 👱🏾‍♀️ 👱🏾‍♀ 👱🏿‍♀️ 👱🏿‍♀ 👱‍♂️ 👱‍♂ 👱🏻‍♂️ 👱🏻‍♂ 👱🏼‍♂️ 👱🏼‍♂ 👱🏽‍♂️ 👱🏽‍♂ 👱🏾‍♂️ 👱🏾‍♂ 👱🏿‍♂️ 👱🏿‍♂ 🧓
🧓🏻 🧓🏼 🧓🏽 🧓🏾 🧓🏿 👴 👴🏻 👴🏼 👴🏽 👴🏾 👴🏿 👵 👵🏻 👵🏼 👵🏽 👵🏾 👵🏿 🙍 🙍🏻 🙍🏼 🙍🏽 🙍🏾 🙍🏿 🙍‍♂️ 🙍‍♂ 🙍🏻‍♂️ 🙍🏻‍♂ 🙍🏼‍♂️ 🙍🏼‍♂ 🙍🏽‍♂️
🙍🏽‍♂ 🙍🏾‍♂️ 🙍🏾‍♂ 🙍🏿‍♂️ 🙍🏿‍♂ 🙍‍♀️ 🙍‍♀ 🙍🏻‍♀️ 🙍🏻‍♀ 🙍🏼‍♀️ 🙍🏼‍♀ 🙍🏽‍♀️ 🙍🏽‍♀ 🙍🏾‍♀️ 🙍🏾‍♀ 🙍🏿‍♀️ 🙍🏿‍♀ 🙎 🙎🏻 🙎🏼 🙎🏽 🙎🏾 🙎🏿 🙎‍♂️ 🙎‍♂ 🙎🏻‍♂️ 🙎🏻‍♂ 🙎🏼‍♂️ 🙎🏼‍♂ 🙎🏽‍♂️
🙎🏽‍♂ 🙎🏾‍♂️ 🙎🏾‍♂ 🙎🏿‍♂️ 🙎🏿‍♂ 🙎‍♀️ 🙎‍♀ 🙎🏻‍♀️ 🙎🏻‍♀ 🙎🏼‍♀️ 🙎🏼‍♀ 🙎🏽‍♀️ 🙎🏽‍♀ 🙎🏾‍♀️ 🙎🏾‍♀ 🙎🏿‍♀️ 🙎🏿‍♀ 🙅 🙅🏻 🙅🏼 🙅🏽 🙅🏾 🙅🏿 🙅‍♂️ 🙅‍♂ 🙅🏻‍♂️ 🙅🏻‍♂ 🙅🏼‍♂️ 🙅🏼‍♂ 🙅🏽‍♂️
🙅🏽‍♂ 🙅🏾‍♂️ 🙅🏾‍♂ 🙅🏿‍♂️ 🙅🏿‍♂ 🙅‍♀️ 🙅‍♀ 🙅🏻‍♀️ 🙅🏻‍♀ 🙅🏼‍♀️ 🙅🏼‍♀ 🙅🏽‍♀️ 🙅🏽‍♀ 🙅🏾‍♀️ 🙅🏾‍♀ 🙅🏿‍♀️ 🙅🏿‍♀ 🙆 🙆🏻 🙆🏼 🙆🏽 🙆🏾 🙆🏿 🙆‍♂️ 🙆‍♂ 🙆🏻‍♂️ 🙆🏻‍♂ 🙆🏼‍♂️ 🙆🏼‍♂ 🙆🏽‍♂️
🙆🏽‍♂ 🙆🏾‍♂️ 🙆🏾‍♂ 🙆🏿‍♂️ 🙆🏿‍♂ 🙆‍♀️ 🙆‍♀ 🙆🏻‍♀️ 🙆🏻‍♀ 🙆🏼‍♀️ 🙆🏼‍♀ 🙆🏽‍♀️ 🙆🏽‍♀ 🙆🏾‍♀️ 🙆🏾‍♀ 🙆🏿‍♀️ 🙆🏿‍♀ 💁 💁🏻 💁🏼 💁🏽 💁🏾 💁🏿 💁‍♂️ 💁‍♂ 💁🏻‍♂️ 💁🏻‍♂ 💁🏼‍♂️ 💁🏼‍♂ 💁🏽‍♂️
💁🏽‍♂ 💁🏾‍♂️ 💁🏾‍♂ 💁🏿‍♂️ 💁🏿‍♂ 💁‍♀️ 💁‍♀ 💁🏻‍♀️ 💁🏻‍♀ 💁🏼‍♀️ 💁🏼‍♀ 💁🏽‍♀️ 💁🏽‍♀ 💁🏾‍♀️ 💁🏾‍♀ 💁🏿‍♀️ 💁🏿‍♀ 🙋 🙋🏻 🙋🏼 🙋🏽 🙋🏾 🙋🏿 🙋‍♂️ 🙋‍♂ 🙋🏻‍♂️ 🙋🏻‍♂ 🙋🏼‍♂️ 🙋🏼‍♂ 🙋🏽‍♂️
🙋🏽‍♂ 🙋🏾‍♂️ 🙋🏾‍♂ 🙋🏿‍♂️ 🙋🏿‍♂ 🙋‍♀️ 🙋‍♀ 🙋🏻‍♀️ 🙋🏻‍♀ 🙋🏼‍♀️ 🙋🏼‍♀ 🙋🏽‍♀️ 🙋🏽‍♀ 🙋🏾‍♀️ 🙋🏾‍♀ 🙋🏿‍♀️ 🙋🏿‍♀ 🧏 🧏🏻 🧏🏼 🧏🏽 🧏🏾 🧏🏿 🧏‍♂️ 🧏‍♂ 🧏🏻‍♂️ 🧏🏻‍♂ 🧏🏼‍♂️ 🧏🏼‍♂ 🧏🏽‍♂️
🧏🏽‍♂ 🧏🏾‍♂️ 🧏🏾‍♂ 🧏🏿‍♂️ 🧏🏿‍♂ 🧏‍♀️ 🧏‍♀ 🧏🏻‍♀️ 🧏🏻‍♀ 🧏🏼‍♀️ 🧏🏼‍♀ 🧏🏽‍♀️ 🧏🏽‍♀ 🧏🏾‍♀️ 🧏🏾‍♀ 🧏🏿‍♀️ 🧏🏿‍♀ 🙇 🙇🏻 🙇🏼 🙇🏽 🙇🏾 🙇🏿 🙇‍♂️ 🙇‍♂ 🙇🏻‍♂️ 🙇🏻‍♂ 🙇🏼‍♂️ 🙇🏼‍♂ 🙇🏽‍♂️
🙇🏽‍♂ 🙇🏾‍♂️ 🙇🏾‍♂ 🙇🏿‍♂️ 🙇🏿‍♂ 🙇‍♀️ 🙇‍♀ 🙇🏻‍♀️ 🙇🏻‍♀ 🙇🏼‍♀️ 🙇🏼‍♀ 🙇🏽‍♀️ 🙇🏽‍♀ 🙇🏾‍♀️ 🙇🏾‍♀ 🙇🏿‍♀️ 🙇🏿‍♀ 🤦 🤦🏻 🤦🏼 🤦🏽 🤦🏾 🤦🏿 🤦‍♂️ 🤦‍♂ 🤦🏻‍♂️ 🤦🏻‍♂ 🤦🏼‍♂️ 🤦🏼‍♂ 🤦🏽‍♂️
🤦🏽‍♂ 🤦🏾‍♂️ 🤦🏾‍♂ 🤦🏿‍♂️ 🤦🏿‍♂ 🤦‍♀️ 🤦‍♀ 🤦🏻‍♀️ 🤦🏻‍♀ 🤦🏼‍♀️ 🤦🏼‍♀ 🤦🏽‍♀️ 🤦🏽‍♀ 🤦🏾‍♀️ 🤦🏾‍♀ 🤦🏿‍♀️ 🤦🏿‍♀ 🤷 🤷🏻 🤷🏼 🤷🏽 🤷🏾 🤷🏿 🤷‍♂️ 🤷‍♂ 🤷🏻‍♂️ 🤷🏻‍♂ 🤷🏼‍♂️ 🤷🏼‍♂ 🤷🏽‍♂️
🤷🏽‍♂ 🤷🏾‍♂️ 🤷🏾‍♂ 🤷🏿‍♂️ 🤷🏿‍♂ 🤷‍♀️ 🤷‍♀ 🤷🏻‍♀️ 🤷🏻‍♀ 🤷🏼‍♀️ 🤷🏼‍♀ 🤷🏽‍♀️ 🤷🏽‍♀ 🤷🏾‍♀️ 🤷🏾‍♀ 🤷🏿‍♀️ 🤷🏿‍♀ 🧑‍⚕️ 🧑‍⚕ 🧑🏻‍⚕️ 🧑🏻‍⚕ 🧑🏼‍⚕️ 🧑🏼‍⚕ 🧑🏽‍⚕️ 🧑🏽‍⚕ 🧑🏾‍⚕️ 🧑🏾‍⚕ 🧑🏿‍⚕️ 🧑🏿‍⚕ 👨‍⚕️
👨‍⚕ 👨🏻‍⚕️ 👨🏻‍⚕ 👨🏼‍⚕️ 👨🏼‍⚕ 👨🏽‍⚕️ 👨🏽‍⚕ 👨🏾‍⚕️ 👨🏾‍⚕ 👨🏿‍⚕️ 👨🏿‍⚕ 👩‍⚕️ 👩‍⚕ 👩🏻‍⚕️ 👩🏻‍⚕ 👩🏼‍⚕️ 👩🏼‍⚕ 👩🏽‍⚕️ 👩🏽‍⚕ 👩🏾‍⚕️ 👩🏾‍⚕ 👩🏿‍⚕️ 👩🏿‍⚕ 🧑‍🎓 🧑🏻‍🎓 🧑🏼‍🎓 🧑🏽‍🎓 🧑🏾‍🎓 🧑🏿‍🎓 👨‍🎓
👨🏻‍🎓 👨🏼‍🎓 👨🏽‍🎓 👨🏾‍🎓 👨🏿‍🎓 👩‍🎓 👩🏻‍🎓 👩🏼‍🎓 👩🏽‍🎓 👩🏾‍🎓 👩🏿‍🎓 🧑‍🏫 🧑🏻‍🏫 🧑🏼‍🏫 🧑🏽‍🏫 🧑🏾‍🏫 🧑🏿‍🏫 👨‍🏫 👨🏻‍🏫 👨🏼‍🏫 👨🏽‍🏫 👨🏾‍🏫 👨🏿‍🏫 👩‍🏫 👩🏻‍🏫 👩🏼‍🏫 👩🏽‍🏫 👩🏾‍🏫 👩🏿‍🏫 🧑‍⚖️
🧑‍⚖ 🧑🏻‍⚖️ 🧑🏻‍⚖ 🧑🏼‍⚖️ 🧑🏼‍⚖ 🧑🏽‍⚖️ 🧑🏽‍⚖ 🧑🏾‍⚖️ 🧑🏾‍⚖ 🧑🏿‍⚖️ 🧑🏿‍⚖ 👨‍⚖️ 👨‍⚖ 👨🏻‍⚖️ 👨🏻‍⚖ 👨🏼‍⚖️ 👨🏼‍⚖ 👨🏽‍⚖️ 👨🏽‍⚖ 👨🏾‍⚖️ 👨🏾‍⚖ 👨🏿‍⚖️ 👨🏿‍⚖ 👩‍⚖️ 👩‍⚖ 👩🏻‍⚖️ 👩🏻‍⚖ 👩🏼‍⚖️ 👩🏼‍⚖ 👩🏽‍⚖️
👩🏽‍⚖ 👩🏾‍⚖️ 👩🏾‍⚖ 👩🏿‍⚖️ 👩🏿‍⚖ 🧑‍🌾 🧑🏻‍🌾 🧑🏼‍🌾 🧑🏽‍🌾 🧑🏾‍🌾 🧑🏿‍🌾 👨‍🌾 👨🏻‍🌾 👨🏼‍🌾 👨🏽‍🌾 👨🏾‍🌾 👨🏿‍🌾 👩‍🌾 👩🏻‍🌾 👩🏼‍🌾 👩🏽‍🌾 👩🏾‍🌾 👩🏿‍🌾 🧑‍🍳 🧑🏻‍🍳 🧑🏼‍🍳 🧑🏽‍🍳 🧑🏾‍🍳 🧑🏿‍🍳 👨‍🍳
👨🏻‍🍳 👨🏼‍🍳 👨🏽‍🍳 👨🏾‍🍳 👨🏿‍🍳 👩‍🍳 👩🏻‍🍳 👩🏼‍🍳 👩🏽‍🍳 👩🏾‍🍳 👩🏿‍🍳 🧑‍🔧 🧑🏻‍🔧 🧑🏼‍🔧 🧑🏽‍🔧 🧑🏾‍🔧 🧑🏿‍🔧 👨‍🔧 👨🏻‍🔧 👨🏼‍🔧 👨🏽‍🔧 👨🏾‍🔧 👨🏿‍🔧 👩‍🔧 👩🏻‍🔧 👩🏼‍🔧 👩🏽‍🔧 👩🏾‍🔧 👩🏿‍🔧 🧑‍🏭
🧑🏻‍🏭 🧑🏼‍🏭 🧑🏽‍🏭 🧑🏾‍🏭 🧑🏿‍🏭 👨‍🏭 👨🏻‍🏭 👨🏼‍🏭 👨🏽‍🏭 👨🏾‍🏭 👨🏿‍🏭 👩‍🏭 👩🏻‍🏭 👩🏼‍🏭 👩🏽‍🏭 👩🏾‍🏭 👩🏿‍🏭 🧑‍💼 🧑🏻‍💼 🧑🏼‍💼 🧑🏽‍💼 🧑🏾‍💼 🧑🏿‍💼 👨‍💼 👨🏻‍💼 👨🏼‍💼 👨🏽‍💼 👨🏾‍💼 👨🏿‍💼 👩‍💼
👩🏻‍💼 👩🏼‍💼 👩🏽‍💼 👩🏾‍💼 👩🏿‍💼 🧑‍🔬 🧑🏻‍🔬 🧑🏼‍🔬 🧑🏽‍🔬 🧑🏾‍🔬 🧑🏿‍🔬 👨‍🔬 👨🏻‍🔬 👨🏼‍🔬 👨🏽‍🔬 👨🏾‍🔬 👨🏿‍🔬 👩‍🔬 👩🏻‍🔬 👩🏼‍🔬 👩🏽‍🔬 👩🏾‍🔬 👩🏿‍🔬 🧑‍💻 🧑🏻‍💻 🧑🏼‍💻 🧑🏽‍💻 🧑🏾‍💻 🧑🏿‍💻 👨‍💻
👨🏻‍💻 👨🏼‍💻 👨🏽‍💻 👨🏾‍💻 👨🏿‍💻 👩‍💻 👩🏻‍💻 👩🏼‍💻 👩🏽‍💻 👩🏾‍💻 👩🏿‍💻 🧑‍🎤 🧑🏻‍🎤 🧑🏼‍🎤 🧑🏽‍🎤 🧑🏾‍🎤 🧑🏿‍🎤 👨‍🎤 👨🏻‍🎤 👨🏼‍🎤 👨🏽‍🎤 👨🏾‍🎤 👨🏿‍🎤 👩‍🎤 👩🏻‍🎤 👩🏼‍🎤 👩🏽‍🎤 👩🏾‍🎤 👩🏿‍🎤 🧑‍🎨
🧑🏻‍🎨 🧑🏼‍🎨 🧑🏽‍🎨 🧑🏾‍🎨 🧑🏿‍🎨 👨‍🎨 👨🏻‍🎨 👨🏼‍🎨 👨🏽‍🎨 👨🏾‍🎨 👨🏿‍🎨 👩‍🎨 👩🏻‍🎨 👩🏼‍🎨 👩🏽‍🎨 👩🏾‍🎨 👩🏿‍🎨 🧑‍✈️ 🧑‍✈ 🧑🏻‍✈️ 🧑🏻‍✈ 🧑🏼‍✈️ 🧑🏼‍✈ 🧑🏽‍✈️ 🧑🏽‍✈ 🧑🏾‍✈️ 🧑🏾‍✈ 🧑🏿‍✈️ 🧑🏿‍✈ 👨‍✈️
👨‍✈ 👨🏻‍✈️ 👨🏻‍✈ 👨🏼‍✈️ 👨🏼‍✈ 👨🏽‍✈️ 👨🏽‍✈ 👨🏾‍✈️ 👨🏾‍✈ 👨🏿‍✈️ 👨🏿‍✈ 👩‍✈️ 👩‍✈ 👩🏻‍✈️ 👩🏻‍✈ 👩🏼‍✈️ 👩🏼‍✈ 👩🏽‍✈️ 👩🏽‍✈ 👩🏾‍✈️ 👩🏾‍✈ 👩🏿‍✈️ 👩🏿‍✈ 🧑‍🚀 🧑🏻‍🚀 🧑🏼‍🚀 🧑🏽‍🚀 🧑🏾‍🚀 🧑🏿‍🚀 👨‍🚀
👨🏻‍🚀 👨🏼‍🚀 👨🏽‍🚀 👨🏾‍🚀 👨🏿‍🚀 👩‍🚀 👩🏻‍🚀 👩🏼‍🚀 👩🏽‍🚀 👩🏾‍🚀 👩🏿‍🚀 🧑‍🚒 🧑🏻‍🚒 🧑🏼‍🚒 🧑🏽‍🚒 🧑🏾‍🚒 🧑🏿‍🚒 👨‍🚒 👨🏻‍🚒 👨🏼‍🚒 👨🏽‍🚒 👨🏾‍🚒 👨🏿‍🚒 👩‍🚒 👩🏻‍🚒 👩🏼‍🚒 👩🏽‍🚒 👩🏾‍🚒 👩🏿‍🚒 👮
👮🏻 👮🏼 👮🏽 👮🏾 👮🏿 👮‍♂️ 👮‍♂ 👮🏻‍♂️ 👮🏻‍♂ 👮🏼‍♂️ 👮🏼‍♂ 👮🏽‍♂️ 👮🏽‍♂ 👮🏾‍♂️ 👮🏾‍♂ 👮🏿‍♂️ 👮🏿‍♂ 👮‍♀️ 👮‍♀ 👮🏻‍♀️ 👮🏻‍♀ 👮🏼‍♀️ 👮🏼‍♀ 👮🏽‍♀️ 👮🏽‍♀ 👮🏾‍♀️ 👮🏾‍♀ 👮🏿‍♀️ 👮🏿‍♀ 🕵️
🕵 🕵🏻 🕵🏼 🕵🏽 🕵🏾 🕵🏿 🕵️‍♂️ 🕵‍♂️ 🕵️‍♂ 🕵‍♂ 🕵🏻‍♂️ 🕵🏻‍♂ 🕵🏼‍♂️ 🕵🏼‍♂ 🕵🏽‍♂️ 🕵🏽‍♂ 🕵🏾‍♂️ 🕵🏾‍♂ 🕵🏿‍♂️ 🕵🏿‍♂ 🕵️‍♀️ 🕵‍♀️ 🕵️‍♀ 🕵‍♀ 🕵🏻‍♀️ 🕵🏻‍♀ 🕵🏼‍♀️ 🕵🏼‍♀ 🕵🏽‍♀️ 🕵🏽‍♀
🕵🏾‍♀️ 🕵🏾‍♀ 🕵🏿‍♀️ 🕵🏿‍♀ 💂 💂🏻 💂🏼 💂🏽 💂🏾 💂🏿 💂‍♂️ 💂‍♂ 💂🏻‍♂️ 💂🏻‍♂ 💂🏼‍♂️ 💂🏼‍♂ 💂🏽‍♂️ 💂🏽‍♂ 💂🏾‍♂️ 💂🏾‍♂ 💂🏿‍♂️ 💂🏿‍♂ 💂‍♀️ 💂‍♀ 💂🏻‍♀️ 💂🏻‍♀ 💂🏼‍♀️ 💂🏼‍♀ 💂🏽‍♀️ 💂🏽‍♀
💂🏾‍♀️ 💂🏾‍♀ 💂🏿‍♀️ 💂🏿‍♀ 🥷 🥷🏻 🥷🏼 🥷🏽 🥷🏾 🥷🏿 👷 👷🏻 👷🏼 👷🏽 👷🏾 👷🏿 👷‍♂️ 👷‍♂ 👷🏻‍♂️ 👷🏻‍♂ 👷🏼‍♂️ 👷🏼‍♂ 👷🏽‍♂️ 👷🏽‍♂ 👷🏾‍♂️ 👷🏾‍♂ 👷🏿‍♂️ 👷🏿‍♂ 👷‍♀️ 👷‍♀
👷🏻‍♀️ 👷🏻‍♀ 👷🏼‍♀️ 👷🏼‍♀ 👷🏽‍♀️ 👷🏽‍♀ 👷🏾‍♀️ 👷🏾‍♀ 👷🏿‍♀️ 👷🏿‍♀ 🫅 🫅🏻 🫅🏼 🫅🏽 🫅🏾 🫅🏿 🤴 🤴🏻 🤴🏼 🤴🏽 🤴🏾 🤴🏿 👸 👸🏻 👸🏼 👸🏽 👸🏾 👸🏿 👳 👳🏻
👳🏼 👳🏽 👳🏾 👳🏿 👳‍♂️ 👳‍♂ 👳🏻‍♂️ 👳🏻‍♂ 👳🏼‍♂️ 👳🏼‍♂ 👳🏽‍♂️ 👳🏽‍♂ 👳🏾‍♂️ 👳🏾‍♂ 👳🏿‍♂️ 👳🏿‍♂ 👳‍♀️ 👳‍♀ 👳🏻‍♀️ 👳🏻‍♀ 👳🏼‍♀️ 👳🏼‍♀ 👳🏽‍♀️ 👳🏽‍♀ 👳🏾‍♀️ 👳🏾‍♀ 👳🏿‍♀️ 👳🏿‍♀ 👲 👲🏻
👲🏼 👲🏽 👲🏾 👲🏿 🧕 🧕🏻 🧕🏼 🧕🏽 🧕🏾 🧕🏿 🤵 🤵🏻 🤵🏼 🤵🏽 🤵🏾 🤵🏿 🤵‍♂️ 🤵‍♂ 🤵🏻‍♂️ 🤵🏻‍♂ 🤵🏼‍♂️ 🤵🏼‍♂ 🤵🏽‍♂️ 🤵🏽‍♂ 🤵🏾‍♂️ 🤵🏾‍♂ 🤵🏿‍♂️ 🤵🏿‍♂ 🤵‍♀️ 🤵‍♀
🤵🏻‍♀️ 🤵🏻‍♀ 🤵🏼‍♀️ 🤵🏼‍♀ 🤵🏽‍♀️ 🤵🏽‍♀ 🤵🏾‍♀️ 🤵🏾‍♀ 🤵🏿‍♀️ 🤵🏿‍♀ 👰 👰🏻 👰🏼 👰🏽 👰🏾 👰🏿 👰‍♂️ 👰‍♂ 👰🏻‍♂️ 👰🏻‍♂ 👰🏼‍♂️ 👰🏼‍♂ 👰🏽‍♂️ 👰🏽‍♂ 👰🏾‍♂️ 👰🏾‍♂ 👰🏿‍♂️ 👰🏿‍♂ 👰‍♀️ 👰‍♀
👰🏻‍♀️ 👰🏻‍♀ 👰🏼‍♀️ 👰🏼‍♀ 👰🏽‍♀️ 👰🏽‍♀ 👰🏾‍♀️ 👰🏾‍♀ 👰🏿‍♀️ 👰🏿‍♀ 🤰 🤰🏻 🤰🏼 🤰🏽 🤰🏾 🤰🏿 🫃 🫃🏻 🫃🏼 🫃🏽 🫃🏾 🫃🏿 🫄 🫄🏻 🫄🏼 🫄🏽 🫄🏾 🫄🏿 🤱 🤱🏻
🤱🏼 🤱🏽 🤱🏾 🤱🏿 👩‍🍼 👩🏻‍🍼 👩🏼‍🍼 👩🏽‍🍼 👩🏾‍🍼 👩🏿‍🍼 👨‍🍼 👨🏻‍🍼 👨🏼‍🍼 👨🏽‍🍼 👨🏾‍🍼 👨🏿‍🍼 🧑‍🍼 🧑🏻‍🍼 🧑🏼‍🍼 🧑🏽‍🍼 🧑🏾‍🍼 🧑🏿‍🍼 👼 👼🏻 👼🏼 👼🏽 👼🏾 👼🏿 🎅 🎅🏻
🎅🏼 🎅🏽 🎅🏾 🎅🏿 🤶 🤶🏻 🤶🏼 🤶🏽 🤶🏾 🤶🏿 🧑‍🎄 🧑🏻‍🎄 🧑🏼‍🎄 🧑🏽‍🎄 🧑🏾‍🎄 🧑🏿‍🎄 🦸 🦸🏻 🦸🏼 🦸🏽 🦸🏾 🦸🏿 🦸‍♂️ 🦸‍♂ 🦸🏻‍♂️ 🦸🏻‍♂ 🦸🏼‍♂️ 🦸🏼‍♂ 🦸🏽‍♂️ 🦸🏽‍♂
🦸🏾‍♂️ 🦸🏾‍♂ 🦸🏿‍♂️ 🦸🏿‍♂ 🦸‍♀️ 🦸‍♀ 🦸🏻‍♀️ 🦸🏻‍♀ 🦸🏼‍♀️ 🦸🏼‍♀ 🦸🏽‍♀️ 🦸🏽‍♀ 🦸🏾‍♀️ 🦸🏾‍♀ 🦸🏿‍♀️ 🦸🏿‍♀ 🦹 🦹🏻 🦹🏼 🦹🏽 🦹🏾 🦹🏿 🦹‍♂️ 🦹‍♂ 🦹🏻‍♂️ 🦹🏻‍♂ 🦹🏼‍♂️ 🦹🏼‍♂ 🦹🏽‍♂️ 🦹🏽‍♂
🦹🏾‍♂️ 🦹🏾‍♂ 🦹🏿‍♂️ 🦹🏿‍♂ 🦹‍♀️ 🦹‍♀ 🦹🏻‍♀️ 🦹🏻‍♀ 🦹🏼‍♀️ 🦹🏼‍♀ 🦹🏽‍♀️ 🦹🏽‍♀ 🦹🏾‍♀️ 🦹🏾‍♀ 🦹🏿‍♀️ 🦹🏿‍♀ 🧙 🧙🏻 🧙🏼 🧙🏽 🧙🏾 🧙🏿 🧙‍♂️ 🧙‍♂ 🧙🏻‍♂️ 🧙🏻‍♂ 🧙🏼‍♂️ 🧙🏼‍♂ 🧙🏽‍♂️ 🧙🏽‍♂
🧙🏾‍♂️ 🧙🏾‍♂ 🧙🏿‍♂️ 🧙🏿‍♂ 🧙‍♀️ 🧙‍♀ 🧙🏻‍♀️ 🧙🏻‍♀ 🧙🏼‍♀️ 🧙🏼‍♀ 🧙🏽‍♀️ 🧙🏽‍♀ 🧙🏾‍♀️ 🧙🏾‍♀ 🧙🏿‍♀️ 🧙🏿‍♀ 🧚 🧚🏻 🧚🏼 🧚🏽 🧚🏾 🧚🏿 🧚‍♂️ 🧚‍♂ 🧚🏻‍♂️ 🧚🏻‍♂ 🧚🏼‍♂️ 🧚🏼‍♂ 🧚🏽‍♂️ 🧚🏽‍♂
🧚🏾‍♂️ 🧚🏾‍♂ 🧚🏿‍♂️ 🧚🏿‍♂ 🧚‍♀️ 🧚‍♀ 🧚🏻‍♀️ 🧚🏻‍♀ 🧚🏼‍♀️ 🧚🏼‍♀ 🧚🏽‍♀️ 🧚🏽‍♀ 🧚🏾‍♀️ 🧚🏾‍♀ 🧚🏿‍♀️ 🧚🏿‍♀ 🧛 🧛🏻 🧛🏼 🧛🏽 🧛🏾 🧛🏿 🧛‍♂️ 🧛‍♂ 🧛🏻‍♂️ 🧛🏻‍♂ 🧛🏼‍♂️ 🧛🏼‍♂ 🧛🏽‍♂️ 🧛🏽‍♂
🧛🏾‍♂️ 🧛🏾‍♂ 🧛🏿‍♂️ 🧛🏿‍♂ 🧛‍♀️ 🧛‍♀ 🧛🏻‍♀️ 🧛🏻‍♀ 🧛🏼‍♀️ 🧛🏼‍♀ 🧛🏽‍♀️ 🧛🏽‍♀ 🧛🏾‍♀️ 🧛🏾‍♀ 🧛🏿‍♀️ 🧛🏿‍♀ 🧜 🧜🏻 🧜🏼 🧜🏽 🧜🏾 🧜🏿 🧜‍♂️ 🧜‍♂ 🧜🏻‍♂️ 🧜🏻‍♂ 🧜🏼‍♂️ 🧜🏼‍♂ 🧜🏽‍♂️ 🧜🏽‍♂
🧜🏾‍♂️ 🧜🏾‍♂ 🧜🏿‍♂️ 🧜🏿‍♂ 🧜‍♀️ 🧜‍♀ 🧜🏻‍♀️ 🧜🏻‍♀ 🧜🏼‍♀️ 🧜🏼‍♀ 🧜🏽‍♀️ 🧜🏽‍♀ 🧜🏾‍♀️ 🧜🏾‍♀ 🧜🏿‍♀️ 🧜🏿‍♀ 🧝 🧝🏻 🧝🏼 🧝🏽 🧝🏾 🧝🏿 🧝‍♂️ 🧝‍♂ 🧝🏻‍♂️ 🧝🏻‍♂ 🧝🏼‍♂️ 🧝🏼‍♂ 🧝🏽‍♂️ 🧝🏽‍♂
🧝🏾‍♂️ 🧝🏾‍♂ 🧝🏿‍♂️ 🧝🏿‍♂ 🧝‍♀️ 🧝‍♀ 🧝🏻‍♀️ 🧝🏻‍♀ 🧝🏼‍♀️ 🧝🏼‍♀ 🧝🏽‍♀️ 🧝🏽‍♀ 🧝🏾‍♀️ 🧝🏾‍♀ 🧝🏿‍♀️ 🧝🏿‍♀ 🧞 🧞‍♂️ 🧞‍♂ 🧞‍♀️ 🧞‍♀ 🧟 🧟‍♂️ 🧟‍♂ 🧟‍♀️ 🧟‍♀ 🧌 💆 💆🏻 💆🏼
💆🏽 💆🏾 💆🏿 💆‍♂️ 💆‍♂ 💆🏻‍♂️ 💆🏻‍♂ 💆🏼‍♂️ 💆🏼‍♂ 💆🏽‍♂️ 💆🏽‍♂ 💆🏾‍♂️ 💆🏾‍♂ 💆🏿‍♂️ 💆🏿‍♂ 💆‍♀️ 💆‍♀ 💆🏻‍♀️ 💆🏻‍♀ 💆🏼‍♀️ 💆🏼‍♀ 💆🏽‍♀️ 💆🏽‍♀ 💆🏾‍♀️ 💆🏾‍♀ 💆🏿‍♀️ 💆🏿‍♀ 💇 💇🏻 💇🏼
💇🏽 💇🏾 💇🏿 💇‍♂️ 💇‍♂ 💇🏻‍♂️ 💇🏻‍♂ 💇🏼‍♂️ 💇🏼‍♂ 💇🏽‍♂️ 💇🏽‍♂ 💇🏾‍♂️ 💇🏾‍♂ 💇🏿‍♂️ 💇🏿‍♂ 💇‍♀️ 💇‍♀ 💇🏻‍♀️ 💇🏻‍♀ 💇🏼‍♀️ 💇🏼‍♀ 💇🏽‍♀️ 💇🏽‍♀ 💇🏾‍♀️ 💇🏾‍♀ 💇🏿‍♀️ 💇🏿‍♀ 🚶 🚶🏻 🚶🏼
🚶🏽 🚶🏾 🚶🏿 🚶‍♂️ 🚶‍♂ 🚶🏻‍♂️ 🚶🏻‍♂ 🚶🏼‍♂️ 🚶🏼‍♂ 🚶🏽‍♂️ 🚶🏽‍♂ 🚶🏾‍♂️ 🚶🏾‍♂ 🚶🏿‍♂️ 🚶🏿‍♂ 🚶‍♀️ 🚶‍♀ 🚶🏻‍♀️ 🚶🏻‍♀ 🚶🏼‍♀️ 🚶🏼‍♀ 🚶🏽‍♀️ 🚶🏽‍♀ 🚶🏾‍♀️ 🚶🏾‍♀ 🚶🏿‍♀️ 🚶🏿‍♀ 🚶‍➡️ 🚶‍➡ 🚶🏻‍➡️
🚶🏻‍➡ 🚶🏼‍➡️ 🚶🏼‍➡ 🚶🏽‍➡️ 🚶🏽‍➡ 🚶🏾‍➡️ 🚶🏾‍➡ 🚶🏿‍➡️ 🚶🏿‍➡ 🚶‍♀️‍➡️ 🚶‍♀‍➡️ 🚶‍♀️‍➡ 🚶‍♀‍➡ 🚶🏻‍♀️‍➡️ 🚶🏻‍♀‍➡️ 🚶🏻‍♀️‍➡ 🚶🏻‍♀‍➡ 🚶🏼‍♀️‍➡️ 🚶🏼‍♀‍➡️ 🚶🏼‍♀️‍➡ 🚶🏼‍♀‍➡ 🚶🏽‍♀️‍➡️ 🚶🏽‍♀‍➡️ 🚶🏽‍♀️‍➡ 🚶🏽‍♀‍➡ 🚶🏾‍♀️‍➡️ 🚶🏾‍♀‍➡️ 🚶🏾‍♀️‍➡ 🚶🏾‍♀‍➡ 🚶🏿‍♀️‍➡️
🚶🏿‍♀‍➡️ 🚶🏿‍♀️‍➡ 🚶🏿‍♀‍➡ 🚶‍♂️‍➡️ 🚶‍♂‍➡️ 🚶‍♂️‍➡ 🚶‍♂‍➡ 🚶🏻‍♂️‍➡️ 🚶🏻‍♂‍➡️ 🚶🏻‍♂️‍➡ 🚶🏻‍♂‍➡ 🚶🏼‍♂️‍➡️ 🚶🏼‍♂‍➡️ 🚶🏼‍♂️‍➡ 🚶🏼‍♂‍➡ 🚶🏽‍♂️‍➡️ 🚶🏽‍♂‍➡️ 🚶🏽‍♂️‍➡ 🚶🏽‍♂‍➡ 🚶🏾‍♂️‍➡️ 🚶🏾‍♂‍➡️ 🚶🏾‍♂️‍➡ 🚶🏾‍♂‍➡ 🚶🏿‍♂️‍➡️ 🚶🏿‍♂‍➡️ 🚶🏿‍♂️‍➡ 🚶🏿‍♂‍➡ 🧍 🧍🏻 🧍🏼
🧍🏽 🧍🏾 🧍🏿 🧍‍♂️ 🧍‍♂ 🧍🏻‍♂️ 🧍🏻‍♂ 🧍🏼‍♂️ 🧍🏼‍♂ 🧍🏽‍♂️ 🧍🏽‍♂ 🧍🏾‍♂️ 🧍🏾‍♂ 🧍🏿‍♂️ 🧍🏿‍♂ 🧍‍♀️ 🧍‍♀ 🧍🏻‍♀️ 🧍🏻‍♀ 🧍🏼‍♀️ 🧍🏼‍♀ 🧍🏽‍♀️ 🧍🏽‍♀ 🧍🏾‍♀️ 🧍🏾‍♀ 🧍🏿‍♀️ 🧍🏿‍♀ 🧎 🧎🏻 🧎🏼
🧎🏽 🧎🏾 🧎🏿 🧎‍♂️ 🧎‍♂ 🧎🏻‍♂️ 🧎🏻‍♂ 🧎🏼‍♂️ 🧎🏼‍♂ 🧎🏽‍♂️ 🧎🏽‍♂ 🧎🏾‍♂️ 🧎🏾‍♂ 🧎🏿‍♂️ 🧎🏿‍♂ 🧎‍♀️ 🧎‍♀ 🧎🏻‍♀️ 🧎🏻‍♀ 🧎🏼‍♀️ 🧎🏼‍♀ 🧎🏽‍♀️ 🧎🏽‍♀ 🧎🏾‍♀️ 🧎🏾‍♀ 🧎🏿‍♀️ 🧎🏿‍♀ 🧎‍➡️ 🧎‍➡ 🧎🏻‍➡️
🧎🏻‍➡ 🧎🏼‍➡️ 🧎🏼‍➡ 🧎🏽‍➡️ 🧎🏽‍➡ 🧎🏾‍➡️ 🧎🏾‍➡ 🧎🏿‍➡️ 🧎🏿‍➡ 🧎‍♀️‍➡️ 🧎‍♀‍➡️ 🧎‍♀️‍➡ 🧎‍♀‍➡ 🧎🏻‍♀️‍➡️ 🧎🏻‍♀‍➡️ 🧎🏻‍♀️‍➡ 🧎🏻‍♀‍➡ 🧎🏼‍♀️‍➡️ 🧎🏼‍♀‍➡️ 🧎🏼‍♀️‍➡ 🧎🏼‍♀‍➡ 🧎🏽‍♀️‍➡️ 🧎🏽‍♀‍➡️ 🧎🏽‍♀️‍➡ 🧎🏽‍♀‍➡ 🧎🏾‍♀️‍➡️ 🧎🏾‍♀‍➡️ 🧎🏾‍♀️‍➡ 🧎🏾‍♀‍➡ 🧎🏿‍♀️‍➡️
🧎🏿‍♀‍➡️ 🧎🏿‍♀️‍➡ 🧎🏿‍♀‍➡ 🧎‍♂️‍➡️ 🧎‍♂‍➡️ 🧎‍♂️‍➡ 🧎‍♂‍➡ 🧎🏻‍♂️‍➡️ 🧎🏻‍♂‍➡️ 🧎🏻‍♂️‍➡ 🧎🏻‍♂‍➡ 🧎🏼‍♂️‍➡️ 🧎🏼‍♂‍➡️ 🧎🏼‍♂️‍➡ 🧎🏼‍♂‍➡ 🧎🏽‍♂️‍➡️ 🧎🏽‍♂‍➡️ 🧎🏽‍♂️‍➡ 🧎🏽‍♂‍➡ 🧎🏾‍♂️‍➡️ 🧎🏾‍♂‍➡️ 🧎🏾‍♂️‍➡ 🧎🏾‍♂‍➡ 🧎🏿‍♂️‍➡️ 🧎🏿‍♂‍➡️ 🧎🏿‍♂️‍➡ 🧎🏿‍♂‍➡ 🧑‍🦯 🧑🏻‍🦯 🧑🏼‍🦯
🧑🏽‍🦯 🧑🏾‍🦯 🧑🏿‍🦯 🧑‍🦯‍➡️ 🧑‍🦯‍➡ 🧑🏻‍🦯‍➡️ 🧑🏻‍🦯‍➡ 🧑🏼‍🦯‍➡️ 🧑🏼‍🦯‍➡ 🧑🏽‍🦯‍➡️ 🧑🏽‍🦯‍➡ 🧑🏾‍🦯‍➡️ 🧑🏾‍🦯‍➡ 🧑🏿‍🦯‍➡️ 🧑🏿‍🦯‍➡ 👨‍🦯 👨🏻‍🦯 👨🏼‍🦯 👨🏽‍🦯 👨🏾‍🦯 👨🏿‍🦯 👨‍🦯‍➡️ 👨‍🦯‍➡ 👨🏻‍🦯‍➡️ 👨🏻‍🦯‍➡ 👨🏼‍🦯‍➡️ 👨🏼‍🦯‍➡ 👨🏽‍🦯‍➡️ 👨🏽‍🦯‍➡ 👨🏾‍🦯‍➡️
👨🏾‍🦯‍➡ 👨🏿‍🦯‍➡️ 👨🏿‍🦯‍➡ 👩‍🦯 👩🏻‍🦯 👩🏼‍🦯 👩🏽‍🦯 👩🏾‍🦯 👩🏿‍🦯 👩‍🦯‍➡️ 👩‍🦯‍➡ 👩🏻‍🦯‍➡️ 👩🏻‍🦯‍➡ 👩🏼‍🦯‍➡️ 👩🏼‍🦯‍➡ 👩🏽‍🦯‍➡️ 👩🏽‍🦯‍➡ 👩🏾‍🦯‍➡️ 👩🏾‍🦯‍➡ 👩🏿‍🦯‍➡️ 👩🏿‍🦯‍➡ 🧑‍🦼 🧑🏻‍🦼 🧑🏼‍🦼 🧑🏽‍🦼 🧑🏾‍🦼 🧑🏿‍🦼 🧑‍🦼‍➡️ 🧑‍🦼‍➡ 🧑🏻‍🦼‍➡️
🧑🏻‍🦼‍➡ 🧑🏼‍🦼‍➡️ 🧑🏼‍🦼‍➡ 🧑🏽‍🦼‍➡️ 🧑🏽‍🦼‍➡ 🧑🏾‍🦼‍➡️ 🧑🏾‍🦼‍➡ 🧑🏿‍🦼‍➡️ 🧑🏿‍🦼‍➡ 👨‍🦼 👨🏻‍🦼 👨🏼‍🦼 👨🏽‍🦼 👨🏾‍🦼 👨🏿‍🦼 👨‍🦼‍➡️ 👨‍🦼‍➡ 👨🏻‍🦼‍➡️ 👨🏻‍🦼‍➡ 👨🏼‍🦼‍➡️ 👨🏼‍🦼‍➡ 👨🏽‍🦼‍➡️ 👨🏽‍🦼‍➡ 👨🏾‍🦼‍➡️ 👨🏾‍🦼‍➡ 👨🏿‍🦼‍➡️ 👨🏿‍🦼‍➡ 👩‍🦼 👩🏻‍🦼 👩🏼‍🦼
👩🏽‍🦼 👩🏾‍🦼 👩🏿‍🦼 👩‍🦼‍➡️ 👩‍🦼‍➡ 👩🏻‍🦼‍➡️ 👩🏻‍🦼‍➡ 👩🏼‍🦼‍➡️ 👩🏼‍🦼‍➡ 👩🏽‍🦼‍➡️ 👩🏽‍🦼‍➡ 👩🏾‍🦼‍➡️ 👩🏾‍🦼‍➡ 👩🏿‍🦼‍➡️ 👩🏿‍🦼‍➡ 🧑‍🦽 🧑🏻‍🦽 🧑🏼‍🦽 🧑🏽‍🦽 🧑🏾‍🦽 🧑🏿‍🦽 🧑‍🦽‍➡️ 🧑‍🦽‍➡ 🧑🏻‍🦽‍➡️ 🧑🏻‍🦽‍➡ 🧑🏼‍🦽‍➡️ 🧑🏼‍🦽‍➡ 🧑🏽‍🦽‍➡️ 🧑🏽‍🦽‍➡ 🧑🏾‍🦽‍➡️
🧑🏾‍🦽‍➡ 🧑🏿‍🦽‍➡️ 🧑🏿‍🦽‍➡ 👨‍🦽 👨🏻‍🦽 👨🏼‍🦽 👨🏽‍🦽 👨🏾‍🦽 👨🏿‍🦽 👨‍🦽‍➡️ 👨‍🦽‍➡ 👨🏻‍🦽‍➡️ 👨🏻‍🦽‍➡ 👨🏼‍🦽‍➡️ 👨🏼‍🦽‍➡ 👨🏽‍🦽‍➡️ 👨🏽‍🦽‍➡ 👨🏾‍🦽‍➡️ 👨🏾‍🦽‍➡ 👨🏿‍🦽‍➡️ 👨🏿‍🦽‍➡ 👩‍🦽 👩🏻‍🦽 👩🏼‍🦽 👩🏽‍🦽 👩🏾‍🦽 👩🏿‍🦽 👩‍🦽‍➡️ 👩‍🦽‍➡ 👩🏻‍🦽‍➡️
👩🏻‍🦽‍➡ 👩🏼‍🦽‍➡️ 👩🏼‍🦽‍➡ 👩🏽‍🦽‍➡️ 👩🏽‍🦽‍➡ 👩🏾‍🦽‍➡️ 👩🏾‍🦽‍➡ 👩🏿‍🦽‍➡️ 👩🏿‍🦽‍➡ 🏃 🏃🏻 🏃🏼 🏃🏽 🏃🏾 🏃🏿 🏃‍♂️ 🏃‍♂ 🏃🏻‍♂️ 🏃🏻‍♂ 🏃🏼‍♂️ 🏃🏼‍♂ 🏃🏽‍♂️ 🏃🏽‍♂ 🏃🏾‍♂️ 🏃🏾‍♂ 🏃🏿‍♂️ 🏃🏿‍♂ 🏃‍♀️ 🏃‍♀ 🏃🏻‍♀️
🏃🏻‍♀ 🏃🏼‍♀️ 🏃🏼‍♀ 🏃🏽‍♀️ 🏃🏽‍♀ 🏃🏾‍♀️ 🏃🏾‍♀ 🏃🏿‍♀️ 🏃🏿‍♀ 🏃‍➡️ 🏃‍➡ 🏃🏻‍➡️ 🏃🏻‍➡ 🏃🏼‍➡️ 🏃🏼‍➡ 🏃🏽‍➡️ 🏃🏽‍➡ 🏃🏾‍➡️ 🏃🏾‍➡ 🏃🏿‍➡️ 🏃🏿‍➡ 🏃‍♀️‍➡️ 🏃‍♀‍➡️ 🏃‍♀️‍➡ 🏃‍♀‍➡ 🏃🏻‍♀️‍➡️ 🏃🏻‍♀‍➡️ 🏃🏻‍♀️‍➡ 🏃🏻‍♀‍➡ 🏃🏼‍♀️‍➡️
🏃🏼‍♀‍➡️ 🏃🏼‍♀️‍➡ 🏃🏼‍♀‍➡ 🏃🏽‍♀️‍➡️ 🏃🏽‍♀‍➡️ 🏃🏽‍♀️‍➡ 🏃🏽‍♀‍➡ 🏃🏾‍♀️‍➡️ 🏃🏾‍♀‍➡️ 🏃🏾‍♀️‍➡ 🏃🏾‍♀‍➡ 🏃🏿‍♀️‍➡️ 🏃🏿‍♀‍➡️ 🏃🏿‍♀️‍➡ 🏃🏿‍♀‍➡ 🏃‍♂️‍➡️ 🏃‍♂‍➡️ 🏃‍♂️‍➡ 🏃‍♂‍➡ 🏃🏻‍♂️‍➡️ 🏃🏻‍♂‍➡️ 🏃🏻‍♂️‍➡ 🏃🏻‍♂‍➡ 🏃🏼‍♂️‍➡️ 🏃🏼‍♂‍➡️ 🏃🏼‍♂️‍➡ 🏃🏼‍♂‍➡ 🏃🏽‍♂️‍➡️ 🏃🏽‍♂‍➡️ 🏃🏽‍♂️‍➡
🏃🏽‍♂‍➡ 🏃🏾‍♂️‍➡️ 🏃🏾‍♂‍➡️ 🏃🏾‍♂️‍➡ 🏃🏾‍♂‍➡ 🏃🏿‍♂️‍➡️ 🏃🏿‍♂‍➡️ 🏃🏿‍♂️‍➡ 🏃🏿‍♂‍➡ 💃 💃🏻 💃🏼 💃🏽 💃🏾 💃🏿 🕺 🕺🏻 🕺🏼 🕺🏽 🕺🏾 🕺🏿 🕴️ 🕴 🕴🏻 🕴🏼 🕴🏽 🕴🏾 🕴🏿 👯 👯‍♂️
👯‍♂ 👯‍♀️ 👯‍♀ 🧖 🧖🏻 🧖🏼 🧖🏽 🧖🏾 🧖🏿 🧖‍♂️ 🧖‍♂ 🧖🏻‍♂️ 🧖🏻‍♂ 🧖🏼‍♂️ 🧖🏼‍♂ 🧖🏽‍♂️ 🧖🏽‍♂ 🧖🏾‍♂️ 🧖🏾‍♂ 🧖🏿‍♂️ 🧖🏿‍♂ 🧖‍♀️ 🧖‍♀ 🧖🏻‍♀️ 🧖🏻‍♀ 🧖🏼‍♀️ 🧖🏼‍♀ 🧖🏽‍♀️ 🧖🏽‍♀ 🧖🏾‍♀️
🧖🏾‍♀ 🧖🏿‍♀️ 🧖🏿‍♀ 🧗 🧗🏻 🧗🏼 🧗🏽 🧗🏾 🧗🏿 🧗‍♂️ 🧗‍♂ 🧗🏻‍♂️ 🧗🏻‍♂ 🧗🏼‍♂️ 🧗🏼‍♂ 🧗🏽‍♂️ 🧗🏽‍♂ 🧗🏾‍♂️ 🧗🏾‍♂ 🧗🏿‍♂️ 🧗🏿‍♂ 🧗‍♀️ 🧗‍♀ 🧗🏻‍♀️ 🧗🏻‍♀ 🧗🏼‍♀️ 🧗🏼‍♀ 🧗🏽‍♀️ 🧗🏽‍♀ 🧗🏾‍♀️
🧗🏾‍♀ 🧗🏿‍♀️ 🧗🏿‍♀ 🤺 🏇 🏇🏻 🏇🏼 🏇🏽 🏇🏾 🏇🏿 ⛷️ ⛷ 🏂 🏂🏻 🏂🏼 🏂🏽 🏂🏾 🏂🏿 🏌️ 🏌 🏌🏻 🏌🏼 🏌🏽 🏌🏾 🏌🏿 🏌️‍♂️ 🏌‍♂️ 🏌️‍♂ 🏌‍♂ 🏌🏻‍♂️
🏌🏻‍♂ 🏌🏼‍♂️ 🏌🏼‍♂ 🏌🏽‍♂️ 🏌🏽‍♂ 🏌🏾‍♂️ 🏌🏾‍♂ 🏌🏿‍♂️ 🏌🏿‍♂ 🏌️‍♀️ 🏌‍♀️ 🏌️‍♀ 🏌‍♀ 🏌🏻‍♀️ 🏌🏻‍♀ 🏌🏼‍♀️ 🏌🏼‍♀ 🏌🏽‍♀️ 🏌🏽‍♀ 🏌🏾‍♀️ 🏌🏾‍♀ 🏌🏿‍♀️ 🏌🏿‍♀ 🏄 🏄🏻 🏄🏼 🏄🏽 🏄🏾 🏄🏿 🏄‍♂️
🏄‍♂ 🏄🏻‍♂️ 🏄🏻‍♂ 🏄🏼‍♂️ 🏄🏼‍♂ 🏄🏽‍♂️ 🏄🏽‍♂ 🏄🏾‍♂️ 🏄🏾‍♂ 🏄🏿‍♂️ 🏄🏿‍♂ 🏄‍♀️ 🏄‍♀ 🏄🏻‍♀️ 🏄🏻‍♀ 🏄🏼‍♀️ 🏄🏼‍♀ 🏄🏽‍♀️ 🏄🏽‍♀ 🏄🏾‍♀️ 🏄🏾‍♀ 🏄🏿‍♀️ 🏄🏿‍♀ 🚣 🚣🏻 🚣🏼 🚣🏽 🚣🏾 🚣🏿 🚣‍♂️
🚣‍♂ 🚣🏻‍♂️ 🚣🏻‍♂ 🚣🏼‍♂️ 🚣🏼‍♂ 🚣🏽‍♂️ 🚣🏽‍♂ 🚣🏾‍♂️ 🚣🏾‍♂ 🚣🏿‍♂️ 🚣🏿‍♂ 🚣‍♀️ 🚣‍♀ 🚣🏻‍♀️ 🚣🏻‍♀ 🚣🏼‍♀️ 🚣🏼‍♀ 🚣🏽‍♀️ 🚣🏽‍♀ 🚣🏾‍♀️ 🚣🏾‍♀ 🚣🏿‍♀️ 🚣🏿‍♀ 🏊 🏊🏻 🏊🏼 🏊🏽 🏊🏾 🏊🏿 🏊‍♂️
🏊‍♂ 🏊🏻‍♂️ 🏊🏻‍♂ 🏊🏼‍♂️ 🏊🏼‍♂ 🏊🏽‍♂️ 🏊🏽‍♂ 🏊🏾‍♂️ 🏊🏾‍♂ 🏊🏿‍♂️ 🏊🏿‍♂ 🏊‍♀️ 🏊‍♀ 🏊🏻‍♀️ 🏊🏻‍♀ 🏊🏼‍♀️ 🏊🏼‍♀ 🏊🏽‍♀️ 🏊🏽‍♀ 🏊🏾‍♀️ 🏊🏾‍♀ 🏊🏿‍♀️ 🏊🏿‍♀ ⛹️ ⛹ ⛹🏻 ⛹🏼 ⛹🏽 ⛹🏾 ⛹🏿
⛹️‍♂️ ⛹‍♂️ ⛹️‍♂ ⛹‍♂ ⛹🏻‍♂️ ⛹🏻‍♂ ⛹🏼‍♂️ ⛹🏼‍♂ ⛹🏽‍♂️ ⛹🏽‍♂ ⛹🏾‍♂️ ⛹🏾‍♂ ⛹🏿‍♂️ ⛹🏿‍♂ ⛹️‍♀️ ⛹‍♀️ ⛹️‍♀ ⛹‍♀ ⛹🏻‍♀️ ⛹🏻‍♀ ⛹🏼‍♀️ ⛹🏼‍♀ ⛹🏽‍♀️ ⛹🏽‍♀ ⛹🏾‍♀️ ⛹🏾‍♀ ⛹🏿‍♀️ ⛹🏿‍♀ 🏋️ 🏋
🏋🏻 🏋🏼 🏋🏽 🏋🏾 🏋🏿 🏋️‍♂️ 🏋‍♂️ 🏋️‍♂ 🏋‍♂ 🏋🏻‍♂️ 🏋🏻‍♂ 🏋🏼‍♂️ 🏋🏼‍♂ 🏋🏽‍♂️ 🏋🏽‍♂ 🏋🏾‍♂️ 🏋🏾‍♂ 🏋🏿‍♂️ 🏋🏿‍♂ 🏋️‍♀️ 🏋‍♀️ 🏋️‍♀ 🏋‍♀ 🏋🏻‍♀️ 🏋🏻‍♀ 🏋🏼‍♀️ 🏋🏼‍♀ 🏋🏽‍♀️ 🏋🏽‍♀ 🏋🏾‍♀️
🏋🏾‍♀ 🏋🏿‍♀️ 🏋🏿‍♀ 🚴 🚴🏻 🚴🏼 🚴🏽 🚴🏾 🚴🏿 🚴‍♂️ 🚴‍♂ 🚴🏻‍♂️ 🚴🏻‍♂ 🚴🏼‍♂️ 🚴🏼‍♂ 🚴🏽‍♂️ 🚴🏽‍♂ 🚴🏾‍♂️ 🚴🏾‍♂ 🚴🏿‍♂️ 🚴🏿‍♂ 🚴‍♀️ 🚴‍♀ 🚴🏻‍♀️ 🚴🏻‍♀ 🚴🏼‍♀️ 🚴🏼‍♀ 🚴🏽‍♀️ 🚴🏽‍♀ 🚴🏾‍♀️
🚴🏾‍♀ 🚴🏿‍♀️ 🚴🏿‍♀ 🚵 🚵🏻 🚵🏼 🚵🏽 🚵🏾 🚵🏿 🚵‍♂️ 🚵‍♂ 🚵🏻‍♂️ 🚵🏻‍♂ 🚵🏼‍♂️ 🚵🏼‍♂ 🚵🏽‍♂️ 🚵🏽‍♂ 🚵🏾‍♂️ 🚵🏾‍♂ 🚵🏿‍♂️ 🚵🏿‍♂ 🚵‍♀️ 🚵‍♀ 🚵🏻‍♀️ 🚵🏻‍♀ 🚵🏼‍♀️ 🚵🏼‍♀ 🚵🏽‍♀️ 🚵🏽‍♀ 🚵🏾‍♀️
🚵🏾‍♀ 🚵🏿‍♀️ 🚵🏿‍♀ 🤸 🤸🏻 🤸🏼 🤸🏽 🤸🏾 🤸🏿 🤸‍♂️ 🤸‍♂ 🤸🏻‍♂️ 🤸🏻‍♂ 🤸🏼‍♂️ 🤸🏼‍♂ 🤸🏽‍♂️ 🤸🏽‍♂ 🤸🏾‍♂️ 🤸🏾‍♂ 🤸🏿‍♂️ 🤸🏿‍♂ 🤸‍♀️ 🤸‍♀ 🤸🏻‍♀️ 🤸🏻‍♀ 🤸🏼‍♀️ 🤸🏼‍♀ 🤸🏽‍♀️ 🤸🏽‍♀ 🤸🏾‍♀️
🤸🏾‍♀ 🤸🏿‍♀️ 🤸🏿‍♀ 🤼 🤼‍♂️ 🤼‍♂ 🤼‍♀️ 🤼‍♀ 🤽 🤽🏻 🤽🏼 🤽🏽 🤽🏾 🤽🏿 🤽‍♂️ 🤽‍♂ 🤽🏻‍♂️ 🤽🏻‍♂ 🤽🏼‍♂️ 🤽🏼‍♂ 🤽🏽‍♂️ 🤽🏽‍♂ 🤽🏾‍♂️ 🤽🏾‍♂ 🤽🏿‍♂️ 🤽🏿‍♂ 🤽‍♀️ 🤽‍♀ 🤽🏻‍♀️ 🤽🏻‍♀
🤽🏼‍♀️ 🤽🏼‍♀ 🤽🏽‍♀️ 🤽🏽‍♀ 🤽🏾‍♀️ 🤽🏾‍♀ 🤽🏿‍♀️ 🤽🏿‍♀ 🤾 🤾🏻 🤾🏼 🤾🏽 🤾🏾 🤾🏿 🤾‍♂️ 🤾‍♂ 🤾🏻‍♂️ 🤾🏻‍♂ 🤾🏼‍♂️ 🤾🏼‍♂ 🤾🏽‍♂️ 🤾🏽‍♂ 🤾🏾‍♂️ 🤾🏾‍♂ 🤾🏿‍♂️ 🤾🏿‍♂ 🤾‍♀️ 🤾‍♀ 🤾🏻‍♀️ 🤾🏻‍♀
🤾🏼‍♀️ 🤾🏼‍♀ 🤾🏽‍♀️ 🤾🏽‍♀ 🤾🏾‍♀️ 🤾🏾‍♀ 🤾🏿‍♀️ 🤾🏿‍♀ 🤹 🤹🏻 🤹🏼 🤹🏽 🤹🏾 🤹🏿 🤹‍♂️ 🤹‍♂ 🤹🏻‍♂️ 🤹🏻‍♂ 🤹🏼‍♂️ 🤹🏼‍♂ 🤹🏽‍♂️ 🤹🏽‍♂ 🤹🏾‍♂️ 🤹🏾‍♂ 🤹🏿‍♂️ 🤹🏿‍♂ 🤹‍♀️ 🤹‍♀ 🤹🏻‍♀️ 🤹🏻‍♀
🤹🏼‍♀️ 🤹🏼‍♀ 🤹🏽‍♀️ 🤹🏽‍♀ 🤹🏾‍♀️ 🤹🏾‍♀ 🤹🏿‍♀️ 🤹🏿‍♀ 🧘 🧘🏻 🧘🏼 🧘🏽 🧘🏾 🧘🏿 🧘‍♂️ 🧘‍♂ 🧘🏻‍♂️ 🧘🏻‍♂ 🧘🏼‍♂️ 🧘🏼‍♂ 🧘🏽‍♂️ 🧘🏽‍♂ 🧘🏾‍♂️ 🧘🏾‍♂ 🧘🏿‍♂️ 🧘🏿‍♂ 🧘‍♀️ 🧘‍♀ 🧘🏻‍♀️ 🧘🏻‍♀
🧘🏼‍♀️ 🧘🏼‍♀ 🧘🏽‍♀️ 🧘🏽‍♀ 🧘🏾‍♀️ 🧘🏾‍♀ 🧘🏿‍♀️ 🧘🏿‍♀ 🛀 🛀🏻 🛀🏼 🛀🏽 🛀🏾 🛀🏿 🛌 🛌🏻 🛌🏼 🛌🏽 🛌🏾 🛌🏿 🧑‍🤝‍🧑 🧑🏻‍🤝‍🧑🏻 🧑🏻‍🤝‍🧑🏼 🧑🏻‍🤝‍🧑🏽 🧑🏻‍🤝‍🧑🏾 🧑🏻‍🤝‍🧑🏿 🧑🏼‍🤝‍🧑🏻 🧑🏼‍🤝‍🧑🏼 🧑🏼‍🤝‍🧑🏽 🧑🏼‍🤝‍🧑🏾
🧑🏼‍🤝‍🧑🏿 🧑🏽‍🤝‍🧑🏻 🧑🏽‍🤝‍🧑🏼 🧑🏽‍🤝‍🧑🏽 🧑🏽‍🤝‍🧑🏾 🧑🏽‍🤝‍🧑🏿 🧑🏾‍🤝‍🧑🏻 🧑🏾‍🤝‍🧑🏼 🧑🏾‍🤝‍🧑🏽 🧑🏾‍🤝‍🧑🏾 🧑🏾‍🤝‍🧑🏿 🧑🏿‍🤝‍🧑🏻 🧑🏿‍🤝‍🧑🏼 🧑🏿‍🤝‍🧑🏽 🧑🏿‍🤝‍🧑🏾 🧑🏿‍🤝‍🧑🏿 👭 👭🏻 👩🏻‍🤝‍👩🏼 👩🏻‍🤝‍👩🏽 👩🏻‍🤝‍👩🏾 👩🏻‍🤝‍👩🏿 👩🏼‍🤝‍👩🏻 👭🏼 👩🏼‍🤝‍👩🏽 👩🏼‍🤝‍👩🏾 👩🏼‍🤝‍👩🏿 👩🏽‍🤝‍👩🏻 👩🏽‍🤝‍👩🏼 👭🏽
👩🏽‍🤝‍👩🏾 👩🏽‍🤝‍👩🏿 👩🏾‍🤝‍👩🏻 👩🏾‍🤝‍👩🏼 👩🏾‍🤝‍👩🏽 👭🏾 👩🏾‍🤝‍👩🏿 👩🏿‍🤝‍👩🏻 👩🏿‍🤝‍👩🏼 👩🏿‍🤝‍👩🏽 👩🏿‍🤝‍👩🏾 👭🏿 👫 👫🏻 👩🏻‍🤝‍👨🏼 👩🏻‍🤝‍👨🏽 👩🏻‍🤝‍👨🏾 👩🏻‍🤝‍👨🏿 👩🏼‍🤝‍👨🏻 👫🏼 👩🏼‍🤝‍👨🏽 👩🏼‍🤝‍👨🏾 👩🏼‍🤝‍👨🏿 👩🏽‍🤝‍👨🏻 👩🏽‍🤝‍👨🏼 👫🏽 👩🏽‍🤝‍👨🏾 👩🏽‍🤝‍👨🏿 👩🏾‍🤝‍👨🏻 👩🏾‍🤝‍👨🏼
👩🏾‍🤝‍👨🏽 👫🏾 👩🏾‍🤝‍👨🏿 👩🏿‍🤝‍👨🏻 👩🏿‍🤝‍👨🏼 👩🏿‍🤝‍👨🏽 👩🏿‍🤝‍👨🏾 👫🏿 👬 👬🏻 👨🏻‍🤝‍👨🏼 👨🏻‍🤝‍👨🏽 👨🏻‍🤝‍👨🏾 👨🏻‍🤝‍👨🏿 👨🏼‍🤝‍👨🏻 👬🏼 👨🏼‍🤝‍👨🏽 👨🏼‍🤝‍👨🏾 👨🏼‍🤝‍👨🏿 👨🏽‍🤝‍👨🏻 👨🏽‍🤝‍👨🏼 👬🏽 👨🏽‍🤝‍👨🏾 👨🏽‍🤝‍👨🏿 👨🏾‍🤝‍👨🏻 👨🏾‍🤝‍👨🏼 👨🏾‍🤝‍👨🏽 👬🏾 👨🏾‍🤝‍👨🏿 👨🏿‍🤝‍👨🏻
👨🏿‍🤝‍👨🏼 👨🏿‍🤝‍👨🏽 👨🏿‍🤝‍👨🏾 👬🏿 💏 💏🏻 💏🏼 💏🏽 💏🏾 💏🏿 🧑🏻‍❤️‍💋‍🧑🏼 🧑🏻‍❤‍💋‍🧑🏼 🧑🏻‍❤️‍💋‍🧑🏽 🧑🏻‍❤‍💋‍🧑🏽 🧑🏻‍❤️‍💋‍🧑🏾 🧑🏻‍❤‍💋‍🧑🏾 🧑🏻‍❤️‍💋‍🧑🏿 🧑🏻‍❤‍💋‍🧑🏿 🧑🏼‍❤️‍💋‍🧑🏻 🧑🏼‍❤‍💋‍🧑🏻 🧑🏼‍❤️‍💋‍🧑🏽 🧑🏼‍❤‍💋‍🧑🏽 🧑🏼‍❤️‍💋‍🧑🏾 🧑🏼‍❤‍💋‍🧑🏾 🧑🏼‍❤️‍💋‍🧑🏿 🧑🏼‍❤‍💋‍🧑🏿 🧑🏽‍❤️‍💋‍🧑🏻 🧑🏽‍❤‍💋‍🧑🏻 🧑🏽‍❤️‍💋‍🧑🏼 🧑🏽‍❤‍💋‍🧑🏼
🧑🏽‍❤️‍💋‍🧑🏾 🧑🏽‍❤‍💋‍🧑🏾 🧑🏽‍❤️‍💋‍🧑🏿 🧑🏽‍❤‍💋‍🧑🏿 🧑🏾‍❤️‍💋‍🧑🏻 🧑🏾‍❤‍💋‍🧑🏻 🧑🏾‍❤️‍💋‍🧑🏼 🧑🏾‍❤‍💋‍🧑🏼 🧑🏾‍❤️‍💋‍🧑🏽 🧑🏾‍❤‍💋‍🧑🏽 🧑🏾‍❤️‍💋‍🧑🏿 🧑🏾‍❤‍💋‍🧑🏿 🧑🏿‍❤️‍💋‍🧑🏻 🧑🏿‍❤‍💋‍🧑🏻 🧑🏿‍❤️‍💋‍🧑🏼 🧑🏿‍❤‍💋‍🧑🏼 🧑🏿‍❤️‍💋‍🧑🏽 🧑🏿‍❤‍💋‍🧑🏽 🧑🏿‍❤️‍💋‍🧑🏾 🧑🏿‍❤‍💋‍🧑🏾 👩‍❤️‍💋‍👨 👩‍❤‍💋‍👨 👩🏻‍❤️‍💋‍👨🏻 👩🏻‍❤‍💋‍👨🏻 👩🏻‍❤️‍💋‍👨🏼 👩🏻‍❤‍💋‍👨🏼 👩🏻‍❤️‍💋‍👨🏽 👩🏻‍❤‍💋‍👨🏽 👩🏻‍❤️‍💋‍👨🏾 👩🏻‍❤‍💋‍👨🏾
👩🏻‍❤️‍💋‍👨🏿 👩🏻‍❤‍💋‍👨🏿 👩🏼‍❤️‍💋‍👨🏻 👩🏼‍❤‍💋‍👨🏻 👩🏼‍❤️‍💋‍👨🏼 👩🏼‍❤‍💋‍👨🏼 👩🏼‍❤️‍💋‍👨🏽 👩🏼‍❤‍💋‍👨🏽 👩🏼‍❤️‍💋‍👨🏾 👩🏼‍❤‍💋‍👨🏾 👩🏼‍❤️‍💋‍👨🏿 👩🏼‍❤‍💋‍👨🏿 👩🏽‍❤️‍💋‍👨🏻 👩🏽‍❤‍💋‍👨🏻 👩🏽‍❤️‍💋‍👨🏼 👩🏽‍❤‍💋‍👨🏼 👩🏽‍❤️‍💋‍👨🏽 👩🏽‍❤‍💋‍👨🏽 👩🏽‍❤️‍💋‍👨🏾 👩🏽‍❤‍💋‍👨🏾 👩🏽‍❤️‍💋‍👨🏿 👩🏽‍❤‍💋‍👨🏿 👩🏾‍❤️‍💋‍👨🏻 👩🏾‍❤‍💋‍👨🏻 👩🏾‍❤️‍💋‍👨🏼 👩🏾‍❤‍💋‍👨🏼 👩🏾‍❤️‍💋‍👨🏽 👩🏾‍❤‍💋‍👨🏽 👩🏾‍❤️‍💋‍👨🏾 👩🏾‍❤‍💋‍👨🏾
👩🏾‍❤️‍💋‍👨🏿 👩🏾‍❤‍💋‍👨🏿 👩🏿‍❤️‍💋‍👨🏻 👩🏿‍❤‍💋‍👨🏻 👩🏿‍❤️‍💋‍👨🏼 👩🏿‍❤‍💋‍👨🏼 👩🏿‍❤️‍💋‍👨🏽 👩🏿‍❤‍💋‍👨🏽 👩🏿‍❤️‍💋‍👨🏾 👩🏿‍❤‍💋‍👨🏾 👩🏿‍❤️‍💋‍👨🏿 👩🏿‍❤‍💋‍👨🏿 👨‍❤️‍💋‍👨 👨‍❤‍💋‍👨 👨🏻‍❤️‍💋‍👨🏻 👨🏻‍❤‍💋‍👨🏻 👨🏻‍❤️‍💋‍👨🏼 👨🏻‍❤‍💋‍👨🏼 👨🏻‍❤️‍💋‍👨🏽 👨🏻‍❤‍💋‍👨🏽 👨🏻‍❤️‍💋‍👨🏾 👨🏻‍❤‍💋‍👨🏾 👨🏻‍❤️‍💋‍👨🏿 👨🏻‍❤‍💋‍👨🏿 👨🏼‍❤️‍💋‍👨🏻 👨🏼‍❤‍💋‍👨🏻 👨🏼‍❤️‍💋‍👨🏼 👨🏼‍❤‍💋‍👨🏼 👨🏼‍❤️‍💋‍👨🏽 👨🏼‍❤‍💋‍👨🏽
👨🏼‍❤️‍💋‍👨🏾 👨🏼‍❤‍💋‍👨🏾 👨🏼‍❤️‍💋‍👨🏿 👨🏼‍❤‍💋‍👨🏿 👨🏽‍❤️‍💋‍👨🏻 👨🏽‍❤‍💋‍👨🏻 👨🏽‍❤️‍💋‍👨🏼 👨🏽‍❤‍💋‍👨🏼 👨🏽‍❤️‍💋‍👨🏽 👨🏽‍❤‍💋‍👨🏽 👨🏽‍❤️‍💋‍👨🏾 👨🏽‍❤‍💋‍👨🏾 👨🏽‍❤️‍💋‍👨🏿 👨🏽‍❤‍💋‍👨🏿 👨🏾‍❤️‍💋‍👨🏻 👨🏾‍❤‍💋‍👨🏻 👨🏾‍❤️‍💋‍👨🏼 👨🏾‍❤‍💋‍👨🏼 👨🏾‍❤️‍💋‍👨🏽 👨🏾‍❤‍💋‍👨🏽 👨🏾‍❤️‍💋‍👨🏾 👨🏾‍❤‍💋‍👨🏾 👨🏾‍❤️‍💋‍👨🏿 👨🏾‍❤‍💋‍👨🏿 👨🏿‍❤️‍💋‍👨🏻 👨🏿‍❤‍💋‍👨🏻 👨🏿‍❤️‍💋‍👨🏼 👨🏿‍❤‍💋‍👨🏼 👨🏿‍❤️‍💋‍👨🏽 👨🏿‍❤‍💋‍👨🏽
👨🏿‍❤️‍💋‍👨🏾 👨🏿‍❤‍💋‍👨🏾 👨🏿‍❤️‍💋‍👨🏿 👨🏿‍❤‍💋‍👨🏿 👩‍❤️‍💋‍👩 👩‍❤‍💋‍👩 👩🏻‍❤️‍💋‍👩🏻 👩🏻‍❤‍💋‍👩🏻 👩🏻‍❤️‍💋‍👩🏼 👩🏻‍❤‍💋‍👩🏼 👩🏻‍❤️‍💋‍👩🏽 👩🏻‍❤‍💋‍👩🏽 👩🏻‍❤️‍💋‍👩🏾 👩🏻‍❤‍💋‍👩🏾 👩🏻‍❤️‍💋‍👩🏿 👩🏻‍❤‍💋‍👩🏿 👩🏼‍❤️‍💋‍👩🏻 👩🏼‍❤‍💋‍👩🏻 👩🏼‍❤️‍💋‍👩🏼 👩🏼‍❤‍💋‍👩🏼 👩🏼‍❤️‍💋‍👩🏽 👩🏼‍❤‍💋‍👩🏽 👩🏼‍❤️‍💋‍👩🏾 👩🏼‍❤‍💋‍👩🏾 👩🏼‍❤️‍💋‍👩🏿 👩🏼‍❤‍💋‍👩🏿 👩🏽‍❤️‍💋‍👩🏻 👩🏽‍❤‍💋‍👩🏻 👩🏽‍❤️‍💋‍👩🏼 👩🏽‍❤‍💋‍👩🏼
👩🏽‍❤️‍💋‍👩🏽 👩🏽‍❤‍💋‍👩🏽 👩🏽‍❤️‍💋‍👩🏾 👩🏽‍❤‍💋‍👩🏾 👩🏽‍❤️‍💋‍👩🏿 👩🏽‍❤‍💋‍👩🏿 👩🏾‍❤️‍💋‍👩🏻 👩🏾‍❤‍💋‍👩🏻 👩🏾‍❤️‍💋‍👩🏼 👩🏾‍❤‍💋‍👩🏼 👩🏾‍❤️‍💋‍👩🏽 👩🏾‍❤‍💋‍👩🏽 👩🏾‍❤️‍💋‍👩🏾 👩🏾‍❤‍💋‍👩🏾 👩🏾‍❤️‍💋‍👩🏿 👩🏾‍❤‍💋‍👩🏿 👩🏿‍❤️‍💋‍👩🏻 👩🏿‍❤‍💋‍👩🏻 👩🏿‍❤️‍💋‍👩🏼 👩🏿‍❤‍💋‍👩🏼 👩🏿‍❤️‍💋‍👩🏽 👩🏿‍❤‍💋‍👩🏽 👩🏿‍❤️‍💋‍👩🏾 👩🏿‍❤‍💋‍👩🏾 👩🏿‍❤️‍💋‍👩🏿 👩🏿‍❤‍💋‍👩🏿 💑 💑🏻 💑🏼 💑🏽
💑🏾 💑🏿 🧑🏻‍❤️‍🧑🏼 🧑🏻‍❤‍🧑🏼 🧑🏻‍❤️‍🧑🏽 🧑🏻‍❤‍🧑🏽 🧑🏻‍❤️‍🧑🏾 🧑🏻‍❤‍🧑🏾 🧑🏻‍❤️‍🧑🏿 🧑🏻‍❤‍🧑🏿 🧑🏼‍❤️‍🧑🏻 🧑🏼‍❤‍🧑🏻 🧑🏼‍❤️‍🧑🏽 🧑🏼‍❤‍🧑🏽 🧑🏼‍❤️‍🧑🏾 🧑🏼‍❤‍🧑🏾 🧑🏼‍❤️‍🧑🏿 🧑🏼‍❤‍🧑🏿 🧑🏽‍❤️‍🧑🏻 🧑🏽‍❤‍🧑🏻 🧑🏽‍❤️‍🧑🏼 🧑🏽‍❤‍🧑🏼 🧑🏽‍❤️‍🧑🏾 🧑🏽‍❤‍🧑🏾 🧑🏽‍❤️‍🧑🏿 🧑🏽‍❤‍🧑🏿 🧑🏾‍❤️‍🧑🏻 🧑🏾‍❤‍🧑🏻 🧑🏾‍❤️‍🧑🏼 🧑🏾‍❤‍🧑🏼
🧑🏾‍❤️‍🧑🏽 🧑🏾‍❤‍🧑🏽 🧑🏾‍❤️‍🧑🏿 🧑🏾‍❤‍🧑🏿 🧑🏿‍❤️‍🧑🏻 🧑🏿‍❤‍🧑🏻 🧑🏿‍❤️‍🧑🏼 🧑🏿‍❤‍🧑🏼 🧑🏿‍❤️‍🧑🏽 🧑🏿‍❤‍🧑🏽 🧑🏿‍❤️‍🧑🏾 🧑🏿‍❤‍🧑🏾 👩‍❤️‍👨 👩‍❤‍👨 👩🏻‍❤️‍👨🏻 👩🏻‍❤‍👨🏻 👩🏻‍❤️‍👨🏼 👩🏻‍❤‍👨🏼 👩🏻‍❤️‍👨🏽 👩🏻‍❤‍👨🏽 👩🏻‍❤️‍👨🏾 👩🏻‍❤‍👨🏾 👩🏻‍❤️‍👨🏿 👩🏻‍❤‍👨🏿 👩🏼‍❤️‍👨🏻 👩🏼‍❤‍👨🏻 👩🏼‍❤️‍👨🏼 👩🏼‍❤‍👨🏼 👩🏼‍❤️‍👨🏽 👩🏼‍❤‍👨🏽
👩🏼‍❤️‍👨🏾 👩🏼‍❤‍👨🏾 👩🏼‍❤️‍👨🏿 👩🏼‍❤‍👨🏿 👩🏽‍❤️‍👨🏻 👩🏽‍❤‍👨🏻 👩🏽‍❤️‍👨🏼 👩🏽‍❤‍👨🏼 👩🏽‍❤️‍👨🏽 👩🏽‍❤‍👨🏽 👩🏽‍❤️‍👨🏾 👩🏽‍❤‍👨🏾 👩🏽‍❤️‍👨🏿 👩🏽‍❤‍👨🏿 👩🏾‍❤️‍👨🏻 👩🏾‍❤‍👨🏻 👩🏾‍❤️‍👨🏼 👩🏾‍❤‍👨🏼 👩🏾‍❤️‍👨🏽 👩🏾‍❤‍👨🏽 👩🏾‍❤️‍👨🏾 👩🏾‍❤‍👨🏾 👩🏾‍❤️‍👨🏿 👩🏾‍❤‍👨🏿 👩🏿‍❤️‍👨🏻 👩🏿‍❤‍👨🏻 👩🏿‍❤️‍👨🏼 👩🏿‍❤‍👨🏼 👩🏿‍❤️‍👨🏽 👩🏿‍❤‍👨🏽
👩🏿‍❤️‍👨🏾 👩🏿‍❤‍👨🏾 👩🏿‍❤️‍👨🏿 👩🏿‍❤‍👨🏿 👨‍❤️‍👨 👨‍❤‍👨 👨🏻‍❤️‍👨🏻 👨🏻‍❤‍👨🏻 👨🏻‍❤️‍👨🏼 👨🏻‍❤‍👨🏼 👨🏻‍❤️‍👨🏽 👨🏻‍❤‍👨🏽 👨🏻‍❤️‍👨🏾 👨🏻‍❤‍👨🏾 👨🏻‍❤️‍👨🏿 👨🏻‍❤‍👨🏿 👨🏼‍❤️‍👨🏻 👨🏼‍❤‍👨🏻 👨🏼‍❤️‍👨🏼 👨🏼‍❤‍👨🏼 👨🏼‍❤️‍👨🏽 👨🏼‍❤‍👨🏽 👨🏼‍❤️‍👨🏾 👨🏼‍❤‍👨🏾 👨🏼‍❤️‍👨🏿 👨🏼‍❤‍👨🏿 👨🏽‍❤️‍👨🏻 👨🏽‍❤‍👨🏻 👨🏽‍❤️‍👨🏼 👨🏽‍❤‍👨🏼
👨🏽‍❤️‍👨🏽 👨🏽‍❤‍👨🏽 👨🏽‍❤️‍👨🏾 👨🏽‍❤‍👨🏾 👨🏽‍❤️‍👨🏿 👨🏽‍❤‍👨🏿 👨🏾‍❤️‍👨🏻 👨🏾‍❤‍👨🏻 👨🏾‍❤️‍👨🏼 👨🏾‍❤‍👨🏼 👨🏾‍❤️‍👨🏽 👨🏾‍❤‍👨🏽 👨🏾‍❤️‍👨🏾 👨🏾‍❤‍👨🏾 👨🏾‍❤️‍👨🏿 👨🏾‍❤‍👨🏿 👨🏿‍❤️‍👨🏻 👨🏿‍❤‍👨🏻 👨🏿‍❤️‍👨🏼 👨🏿‍❤‍👨🏼 👨🏿‍❤️‍👨🏽 👨🏿‍❤‍👨🏽 👨🏿‍❤️‍👨🏾 👨🏿‍❤‍👨🏾 👨🏿‍❤️‍👨🏿 👨🏿‍❤‍👨🏿 👩‍❤️‍👩 👩‍❤‍👩 👩🏻‍❤️‍👩🏻 👩🏻‍❤‍👩🏻
👩🏻‍❤️‍👩🏼 👩🏻‍❤‍👩🏼 👩🏻‍❤️‍👩🏽 👩🏻‍❤‍👩🏽 👩🏻‍❤️‍👩🏾 👩🏻‍❤‍👩🏾 👩🏻‍❤️‍👩🏿 👩🏻‍❤‍👩🏿 👩🏼‍❤️‍👩🏻 👩🏼‍❤‍👩🏻 👩🏼‍❤️‍👩🏼 👩🏼‍❤‍👩🏼 👩🏼‍❤️‍👩🏽 👩🏼‍❤‍👩🏽 👩🏼‍❤️‍👩🏾 👩🏼‍❤‍👩🏾 👩🏼‍❤️‍👩🏿 👩🏼‍❤‍👩🏿 👩🏽‍❤️‍👩🏻 👩🏽‍❤‍👩🏻 👩🏽‍❤️‍👩🏼 👩🏽‍❤‍👩🏼 👩🏽‍❤️‍👩🏽 👩🏽‍❤‍👩🏽 👩🏽‍❤️‍👩🏾 👩🏽‍❤‍👩🏾 👩🏽‍❤️‍👩🏿 👩🏽‍❤‍👩🏿 👩🏾‍❤️‍👩🏻 👩🏾‍❤‍👩🏻
👩🏾‍❤️‍👩🏼 👩🏾‍❤‍👩🏼 👩🏾‍❤️‍👩🏽 👩🏾‍❤‍👩🏽 👩🏾‍❤️‍👩🏾 👩🏾‍❤‍👩🏾 👩🏾‍❤️‍👩🏿 👩🏾‍❤‍👩🏿 👩🏿‍❤️‍👩🏻 👩🏿‍❤‍👩🏻 👩🏿‍❤️‍👩🏼 👩🏿‍❤‍👩🏼 👩🏿‍❤️‍👩🏽 👩🏿‍❤‍👩🏽 👩🏿‍❤️‍👩🏾 👩🏿‍❤‍👩🏾 👩🏿‍❤️‍👩🏿 👩🏿‍❤‍👩🏿 👨‍👩‍👦 👨‍👩‍👧 👨‍👩‍👧‍👦 👨‍👩‍👦‍👦 👨‍👩‍👧‍👧 👨‍👨‍👦 👨‍👨‍👧 👨‍👨‍👧‍👦 👨‍👨‍👦‍👦 👨‍👨‍👧‍👧 👩‍👩‍👦 👩‍👩‍👧
👩‍👩‍👧‍👦 👩‍👩‍👦‍👦 👩‍👩‍👧‍👧 👨‍👦 👨‍👦‍👦 👨‍👧 👨‍👧‍👦 👨‍👧‍👧 👩‍👦 👩‍👦‍👦 👩‍👧 👩‍👧‍👦 👩‍👧‍👧 🗣️ 🗣 👤 👥 🫂 👪 🧑‍🧑‍🧒 🧑‍🧑‍🧒‍🧒 🧑‍🧒 🧑‍🧒‍🧒 👣 🏻 🏼 🏽 🏾 🏿 🦰
🦱 🦳 🦲 🐵 🐒 🦍 🦧 🐶 🐕 🦮 🐕‍🦺 🐩 🐺 🦊 🦝 🐱 🐈 🐈‍⬛ 🦁 🐯 🐅 🐆 🐴 🫎 🫏 🐎 🦄 🦓 🦌 🦬
🐮 🐂 🐃 🐄 🐷 🐖 🐗 🐽 🐏 🐑 🐐 🐪 🐫 🦙 🦒 🐘 🦣 🦏 🦛 🐭 🐁 🐀 🐹 🐰 🐇 🐿️ 🐿 🦫 🦔 🦇
🐻 🐻‍❄️ 🐻‍❄ 🐨 🐼 🦥 🦦 🦨 🦘 🦡 🐾 🦃 🐔 🐓 🐣 🐤 🐥 🐦 🐧 🕊️ 🕊 🦅 🦆 🦢 🦉 🦤 🪶 🦩 🦚 🦜
🪽 🐦‍⬛ 🪿 🐦‍🔥 🐸 🐊 🐢 🦎 🐍 🐲 🐉 🦕 🦖 🐳 🐋 🐬 🦭 🐟 🐠 🐡 🦈 🐙 🐚 🪸 🪼 🐌 🦋 🐛 🐜 🐝
🪲 🐞 🦗 🪳 🕷️ 🕷 🕸️ 🕸 🦂 🦟 🪰 🪱 🦠 💐 🌸 💮 🪷 🏵️ 🏵 🌹 🥀 🌺 🌻 🌼 🌷 🪻 🌱 🪴 🌲 🌳
🌴 🌵 🌾 🌿 ☘️ ☘ 🍀 🍁 🍂 🍃 🪹 🪺 🍄 🍇 🍈 🍉 🍊 🍋 🍋‍🟩 🍌 🍍 🥭 🍎 🍏 🍐 🍑 🍒 🍓 🫐 🥝
🍅 🫒 🥥 🥑 🍆 🥔 🥕 🌽 🌶️ 🌶 🫑 🥒 🥬 🥦 🧄 🧅 🥜 🫘 🌰 🫚 🫛 🍄‍🟫 🍞 🥐 🥖 🫓 🥨 🥯 🥞 🧇
🧀 🍖 🍗 🥩 🥓 🍔 🍟 🍕 🌭 🥪 🌮 🌯 🫔 🥙 🧆 🥚 🍳 🥘 🍲 🫕 🥣 🥗 🍿 🧈 🧂 🥫 🍱 🍘 🍙 🍚
🍛 🍜 🍝 🍠 🍢 🍣 🍤 🍥 🥮 🍡 🥟 🥠 🥡 🦀 🦞 🦐 🦑 🦪 🍦 🍧 🍨 🍩 🍪 🎂 🍰 🧁 🥧 🍫 🍬 🍭
🍮 🍯 🍼 🥛 ☕ 🫖 🍵 🍶 🍾 🍷 🍸 🍹 🍺 🍻 🥂 🥃 🫗 🥤 🧋 🧃 🧉 🧊 🥢 🍽️ 🍽 🍴 🥄 🔪 🫙 🏺
🌍 🌎 🌏 🌐 🗺️ 🗺 🗾 🧭 🏔️ 🏔 ⛰️ ⛰ 🌋 🗻 🏕️ 🏕 🏖️ 🏖 🏜️ 🏜 🏝️ 🏝 🏞️ 🏞 🏟️ 🏟 🏛️ 🏛 🏗️ 🏗
🧱 🪨 🪵 🛖 🏘️ 🏘 🏚️ 🏚 🏠 🏡 🏢 🏣 🏤 🏥 🏦 🏨 🏩 🏪 🏫 🏬 🏭 🏯 🏰 💒 🗼 🗽 ⛪ 🕌 🛕 🕍
⛩️ ⛩ 🕋 ⛲ ⛺ 🌁 🌃 🏙️ 🏙 🌄 🌅 🌆 🌇 🌉 ♨️ ♨ 🎠 🛝 🎡 🎢 💈 🎪 🚂 🚃 🚄 🚅 🚆 🚇 🚈 🚉
🚊 🚝 🚞 🚋 🚌 🚍 🚎 🚐 🚑 🚒 🚓 🚔 🚕 🚖 🚗 🚘 🚙 🛻 🚚 🚛 🚜 🏎️ 🏎 🏍️ 🏍 🛵 🦽 🦼 🛺 🚲
🛴 🛹 🛼 🚏 🛣️ 🛣 🛤️ 🛤 🛢️ 🛢 ⛽ 🛞 🚨 🚥 🚦 🛑 🚧 ⚓ 🛟 ⛵ 🛶 🚤 🛳️ 🛳 ⛴️ ⛴ 🛥️ 🛥 🚢 ✈️
✈ 🛩️ 🛩 🛫 🛬 🪂 💺 🚁 🚟 🚠 🚡 🛰️ 🛰 🚀 🛸 🛎️ 🛎 🧳 ⌛ ⏳ ⌚ ⏰ ⏱️ ⏱ ⏲️ ⏲ 🕰️ 🕰 🕛 🕧
🕐 🕜 🕑 🕝 🕒 🕞 🕓 🕟 🕔 🕠 🕕 🕡 🕖 🕢 🕗 🕣 🕘 🕤 🕙 🕥 🕚 🕦 🌑 🌒 🌓 🌔 🌕 🌖 🌗 🌘
🌙 🌚 🌛 🌜 🌡️ 🌡 ☀️ ☀ 🌝 🌞 🪐 ⭐ 🌟 🌠 🌌 ☁️ ☁ ⛅ ⛈️ ⛈ 🌤️ 🌤 🌥️ 🌥 🌦️ 🌦 🌧️ 🌧 🌨️ 🌨
🌩️ 🌩 🌪️ 🌪 🌫️ 🌫 🌬️ 🌬 🌀 🌈 🌂 ☂️ ☂ ☔ ⛱️ ⛱ ⚡ ❄️ ❄ ☃️ ☃ ⛄ ☄️ ☄ 🔥 💧 🌊 🎃 🎄 🎆
🎇 🧨 ✨ 🎈 🎉 🎊 🎋 🎍 🎎 🎏 🎐 🎑 🧧 🎀 🎁 🎗️ 🎗 🎟️ 🎟 🎫 🎖️ 🎖 🏆 🏅 🥇 🥈 🥉 ⚽ ⚾ 🥎
🏀 🏐 🏈 🏉 🎾 🥏 🎳 🏏 🏑 🏒 🥍 🏓 🏸 🥊 🥋 🥅 ⛳ ⛸️ ⛸ 🎣 🤿 🎽 🎿 🛷 🥌 🎯 🪀 🪁 🔫 🎱
🔮 🪄 🎮 🕹️ 🕹 🎰 🎲 🧩 🧸 🪅 🪩 🪆 ♠️ ♠ ♥️ ♥ ♦️ ♦ ♣️ ♣ ♟️ ♟ 🃏 🀄 🎴 🎭 🖼️ 🖼 🎨 🧵
🪡 🧶 🪢 👓 🕶️ 🕶 🥽 🥼 🦺 👔 👕 👖 🧣 🧤 🧥 🧦 👗 👘 🥻 🩱 🩲 🩳 👙 👚 🪭 👛 👜 👝 🛍️ 🛍
🎒 🩴 👞 👟 🥾 🥿 👠 👡 🩰 👢 🪮 👑 👒 🎩 🎓 🧢 🪖 ⛑️ ⛑ 📿 💄 💍 💎 🔇 🔈 🔉 🔊 📢 📣 📯
🔔 🔕 🎼 🎵 🎶 🎙️ 🎙 🎚️ 🎚 🎛️ 🎛 🎤 🎧 📻 🎷 🪗 🎸 🎹 🎺 🎻 🪕 🥁 🪘 🪇 🪈 📱 📲 ☎️ ☎ 📞
📟 📠 🔋 🪫 🔌 💻 🖥️ 🖥 🖨️ 🖨 ⌨️ ⌨ 🖱️ 🖱 🖲️ 🖲 💽 💾 💿 📀 🧮 🎥 🎞️ 🎞 📽️ 📽 🎬 📺 📷 📸
📹 📼 🔍 🔎 🕯️ 🕯 💡 🔦 🏮 🪔 📔 📕 📖 📗 📘 📙 📚 📓 📒 📃 📜 📄 📰 🗞️ 🗞 📑 🔖 🏷️ 🏷 💰
🪙 💴 💵 💶 💷 💸 💳 🧾 💹 ✉️ ✉ 📧 📨 📩 📤 📥 📦 📫 📪 📬 📭 📮 🗳️ 🗳 ✏️ ✏ ✒️ ✒ 🖋️ 🖋
🖊️ 🖊 🖌️ 🖌 🖍️ 🖍 📝 💼 📁 📂 🗂️ 🗂 📅 📆 🗒️ 🗒 🗓️ 🗓 📇 📈 📉 📊 📋 📌 📍 📎 🖇️ 🖇 📏 📐
✂️ ✂ 🗃️ 🗃 🗄️ 🗄 🗑️ 🗑 🔒 🔓 🔏 🔐 🔑 🗝️ 🗝 🔨 🪓 ⛏️ ⛏ ⚒️ ⚒ 🛠️ 🛠 🗡️ 🗡 ⚔️ ⚔ 💣 🪃 🏹
🛡️ 🛡 🪚 🔧 🪛 🔩 ⚙️ ⚙ 🗜️ 🗜 ⚖️ ⚖ 🦯 🔗 ⛓️‍💥 ⛓‍💥 ⛓️ ⛓ 🪝 🧰 🧲 🪜 ⚗️ ⚗ 🧪 🧫 🧬 🔬 🔭 📡
💉 🩸 💊 🩹 🩼 🩺 🩻 🚪 🛗 🪞 🪟 🛏️ 🛏 🛋️ 🛋 🪑 🚽 🪠 🚿 🛁 🪤 🪒 🧴 🧷 🧹 🧺 🧻 🪣 🧼 🫧
🪥 🧽 🧯 🛒 🚬 ⚰️ ⚰ 🪦 ⚱️ ⚱ 🧿 🪬 🗿 🪧 🪪 🏧 🚮 🚰 ♿ 🚹 🚺 🚻 🚼 🚾 🛂 🛃 🛄 🛅 ⚠️ ⚠
🚸 ⛔ 🚫 🚳 🚭 🚯 🚱 🚷 📵 🔞 ☢️ ☢ ☣️ ☣ ⬆️ ⬆ ↗️ ↗ ➡️ ➡ ↘️ ↘ ⬇️ ⬇ ↙️ ↙ ⬅️ ⬅ ↖️ ↖
↕️ ↕ ↔️ ↔ ↩️ ↩ ↪️ ↪ ⤴️ ⤴ ⤵️ ⤵ 🔃 🔄 🔙 🔚 🔛 🔜 🔝 🛐 ⚛️ ⚛ 🕉️ 🕉 ✡️ ✡ ☸️ ☸ ☯️ ☯
✝️ ✝ ☦️ ☦ ☪️ ☪ ☮️ ☮ 🕎 🔯 🪯 ♈ ♉ ♊ ♋ ♌ ♍ ♎ ♏ ♐ ♑ ♒ ♓ ⛎ 🔀 🔁 🔂 ▶️ ▶ ⏩
⏭️ ⏭ ⏯️ ⏯ ◀️ ◀ ⏪ ⏮️ ⏮ 🔼 ⏫ 🔽 ⏬ ⏸️ ⏸ ⏹️ ⏹ ⏺️ ⏺ ⏏️ ⏏ 🎦 🔅 🔆 📶 🛜 📳 📴 ♀️ ♀
♂️ ♂ ⚧️ ⚧ ✖️ ✖ ➕ ➖ ➗ 🟰 ♾️ ♾ ‼️ ‼ ⁉️ ⁉ ❓ ❔ ❕ ❗ 〰️ 〰 💱 💲 ⚕️ ⚕ ♻️ ♻ ⚜️ ⚜
🔱 📛 🔰 ⭕ ✅ ☑️ ☑ ✔️ ✔ ❌ ❎ ➰ ➿ 〽️ 〽 ✳️ ✳ ✴️ ✴ ❇️ ❇ ©️ © ®️ ® ™️ ™ #️⃣ #⃣ *️⃣
*⃣ 0️⃣ 0⃣ 1️⃣ 1⃣ 2️⃣ 2⃣ 3️⃣ 3⃣ 4️⃣ 4⃣ 5️⃣ 5⃣ 6️⃣ 6⃣ 7️⃣ 7⃣ 8️⃣ 8⃣ 9️⃣ 9⃣ 🔟 🔠 🔡 🔢 🔣 🔤 🅰️ 🅰 🆎
🅱️ 🅱 🆑 🆒 🆓 ℹ️ ℹ 🆔 Ⓜ️ Ⓜ 🆕 🆖 🅾️ 🅾 🆗 🅿️ 🅿 🆘 🆙 🆚 🈁 🈂️ 🈂 🈷️ 🈷 🈶 🈯 🉐 🈹 🈚
🈲 🉑 🈸 🈴 🈳 ㊗️ ㊗ ㊙️ ㊙ 🈺 🈵 🔴 🟠 🟡 🟢 🔵 🟣 🟤 ⚫ ⚪ 🟥 🟧 🟨 🟩 🟦 🟪 🟫 ⬛ ⬜ ◼️
◼ ◻️ ◻ ◾ ◽ ▪️ ▪ ▫️ ▫ 🔶 🔷 🔸 🔹 🔺 🔻 💠 🔘 🔳 🔲 🏁 🚩 🎌 🏴 🏳️ 🏳 🏳️‍🌈 🏳‍🌈 🏳️‍⚧️ 🏳‍⚧️ 🏳️‍⚧
🏳‍⚧ 🏴‍☠️ 🏴‍☠ 🇦🇨 🇦🇩 🇦🇪 🇦🇫 🇦🇬 🇦🇮 🇦🇱 🇦🇲 🇦🇴 🇦🇶 🇦🇷 🇦🇸 🇦🇹 🇦🇺 🇦🇼 🇦🇽 🇦🇿 🇧🇦 🇧🇧 🇧🇩 🇧🇪 🇧🇫 🇧🇬 🇧🇭 🇧🇮 🇧🇯 🇧🇱
🇧🇲 🇧🇳 🇧🇴 🇧🇶 🇧🇷 🇧🇸 🇧🇹 🇧🇻 🇧🇼 🇧🇾 🇧🇿 🇨🇦 🇨🇨 🇨🇩 🇨🇫 🇨🇬 🇨🇭 🇨🇮 🇨🇰 🇨🇱 🇨🇲 🇨🇳 🇨🇴 🇨🇵 🇨🇷 🇨🇺 🇨🇻 🇨🇼 🇨🇽 🇨🇾
🇨🇿 🇩🇪 🇩🇬 🇩🇯 🇩🇰 🇩🇲 🇩🇴 🇩🇿 🇪🇦 🇪🇨 🇪🇪 🇪🇬 🇪🇭 🇪🇷 🇪🇸 🇪🇹 🇪🇺 🇫🇮 🇫🇯 🇫🇰 🇫🇲 🇫🇴 🇫🇷 🇬🇦 🇬🇧 🇬🇩 🇬🇪 🇬🇫 🇬🇬 🇬🇭
🇬🇮 🇬🇱 🇬🇲 🇬🇳 🇬🇵 🇬🇶 🇬🇷 🇬🇸 🇬🇹 🇬🇺 🇬🇼 🇬🇾 🇭🇰 🇭🇲 🇭🇳 🇭🇷 🇭🇹 🇭🇺 🇮🇨 🇮🇩 🇮🇪 🇮🇱 🇮🇲 🇮🇳 🇮🇴 🇮🇶 🇮🇷 🇮🇸 🇮🇹 🇯🇪
🇯🇲 🇯🇴 🇯🇵 🇰🇪 🇰🇬 🇰🇭 🇰🇮 🇰🇲 🇰🇳 🇰🇵 🇰🇷 🇰🇼 🇰🇾 🇰🇿 🇱🇦 🇱🇧 🇱🇨 🇱🇮 🇱🇰 🇱🇷 🇱🇸 🇱🇹 🇱🇺 🇱🇻 🇱🇾 🇲🇦 🇲🇨 🇲🇩 🇲🇪 🇲🇫
🇲🇬 🇲🇭 🇲🇰 🇲🇱 🇲🇲 🇲🇳 🇲🇴 🇲🇵 🇲🇶 🇲🇷 🇲🇸 🇲🇹 🇲🇺 🇲🇻 🇲🇼 🇲🇽 🇲🇾 🇲🇿 🇳🇦 🇳🇨 🇳🇪 🇳🇫 🇳🇬 🇳🇮 🇳🇱 🇳🇴 🇳🇵 🇳🇷 🇳🇺 🇳🇿
🇴🇲 🇵🇦 🇵🇪 🇵🇫 🇵🇬 🇵🇭 🇵🇰 🇵🇱 🇵🇲 🇵🇳 🇵🇷 🇵🇸 🇵🇹 🇵🇼 🇵🇾 🇶🇦 🇷🇪 🇷🇴 🇷🇸 🇷🇺 🇷🇼 🇸🇦 🇸🇧 🇸🇨 🇸🇩 🇸🇪 🇸🇬 🇸🇭 🇸🇮 🇸🇯
🇸🇰 🇸🇱 🇸🇲 🇸🇳 🇸🇴 🇸🇷 🇸🇸 🇸🇹 🇸🇻 🇸🇽 🇸🇾 🇸🇿 🇹🇦 🇹🇨 🇹🇩 🇹🇫 🇹🇬 🇹🇭 🇹🇯 🇹🇰 🇹🇱 🇹🇲 🇹🇳 🇹🇴 🇹🇷 🇹🇹 🇹🇻 🇹🇼 🇹🇿 🇺🇦
🇺🇬 🇺🇲 🇺🇳 🇺🇸 🇺🇾 🇺🇿 🇻🇦 🇻🇨 🇻🇪 🇻🇬 🇻🇮 🇻🇳 🇻🇺 🇼🇫 🇼🇸 🇽🇰 🇾🇪 🇾🇹 🇿🇦 🇿🇲 🇿🇼 🏴󠁧󠁢󠁥󠁮󠁧󠁿 🏴󠁧󠁢󠁳󠁣󠁴󠁿 🏴󠁧󠁢󠁷󠁬󠁳󠁿
""".split())
# ================== FIM DOS CARGOS POR REAÇÃO ==================

# ================== TRATAMENTO DE ERROS ==================
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.reply(f"Você não tem permissão para usar este comando. {EMOJIS['rage']}")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.reply("Não achei esse usuário no servidor.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.reply(f"Tá faltando coisa no comando! Use `!ajuda` pra ver como faz.")
    else:
        print(f"Erro ignorado: {error}")

@bot.event
async def on_application_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        aviso = f"Você não tem permissão para usar este comando. {EMOJIS['rage']}"
    else:
        print(f"Erro no /{ctx.command.name}: {error}")
        aviso = "Algo deu errado. Confira minhas permissões e tente de novo."
    await ctx.respond(aviso, ephemeral=True)

# ================== KEEP-ALIVE (FLASK) ==================
# Servidor HTTP mínimo só pra dar sinal de vida pro monitor (UptimeRobot/etc)
# e o Render não deixar o Web Service dormir por "falta de atividade".
app_flask = Flask('')

@app_flask.route('/')
def home():
    return "Peteca tá online e de olho em vocês. 👁️"

@app_flask.route('/health')
def health():
    return {"status": "ok", "latencia_ms": round(bot.latency * 1000) if bot.is_ready() else None}, 200

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

async def main():
    async with bot:
        await bot.start(os.getenv("DISCORD_TOKEN"))

if __name__ == "__main__":
    keep_alive()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
