import asyncio
import os
import json
import logging
import time
from typing import List, Optional, Dict, Any
import redis.asyncio as aioredis
from redis.exceptions import RedisError

# إعداد الـ Logging
logger = logging.getLogger(__name__)

# 1. إعدادات البيئة والـ TTLs الافتراضية لمنع تضخم الذاكرة (RAM Bloating)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
PUBSUB_CHANNEL_PREFIX = os.getenv("PUBSUB_CHANNEL_PREFIX", "").strip()


def pubsub_channel(channel_name: str) -> str:
    """Namespace Redis Pub/Sub channels per environment when PUBSUB_CHANNEL_PREFIX is configured."""
    prefix = os.getenv("PUBSUB_CHANNEL_PREFIX", PUBSUB_CHANNEL_PREFIX).strip()
    if not prefix:
        return channel_name
    normalized_prefix = prefix if prefix.endswith(":") else f"{prefix}:"
    if channel_name.startswith(normalized_prefix):
        return channel_name
    return f"{normalized_prefix}{channel_name}"

CHANNELS_CACHE_TTL = int(os.getenv("CHANNELS_CACHE_TTL", 43200))  # 12 ساعة
ADMIN_CHATS_CACHE_TTL = int(os.getenv("ADMIN_CHATS_CACHE_TTL", 43200))  # 12 ساعة
INVITE_LINKS_CACHE_TTL = int(os.getenv("INVITE_LINKS_CACHE_TTL", 86400))  # 24 ساعة

# إنشاء الـ Redis Client Pool
# استخدام decode_responses=True بيوفر خطوة تحويل الـ bytes لنصوص يدوياً ويجعل الكود أنظف
REDIS_CONNECT_TIMEOUT = float(os.getenv("REDIS_CONNECT_TIMEOUT", "1.0"))
REDIS_SOCKET_TIMEOUT = float(os.getenv("REDIS_SOCKET_TIMEOUT", "1.5"))

redis_client: aioredis.Redis = aioredis.from_url(
    REDIS_URL,
    decode_responses=True,
    max_connections=500,  # الحد الأقصى للعمليات العادية (GET, SET, rate-limits, healthchecks)
    socket_timeout=REDIS_SOCKET_TIMEOUT,
    socket_connect_timeout=REDIS_CONNECT_TIMEOUT,
    retry_on_timeout=False
)

# مسبح اتصالات مخصص وحصري لـ Pub/Sub والبث المباشر (SSE / Live streams)
# تم فصله بالكامل عن مسبح العمليات العامة حتى لا تستهلك قنوات الاستماع المفتوحة اتصالات النظام وتتسبب في إيقافه
redis_pubsub_client: aioredis.Redis = aioredis.from_url(
    REDIS_URL,
    decode_responses=True,
    max_connections=500,  # مسبح مخصص للبث المباشر وPubSub لكل المشتركين والمشرفين
    socket_timeout=None,  # عدم فرض timeout على قنوات الاستماع للبث المباشر
    socket_connect_timeout=5.0,
    retry_on_timeout=True
)

# ==========================================
# 2. دوال المساعدة لإدارة الكاش والـ CRUD الآمن
# ==========================================

async def save_channels_cache(telegram_account_id: int, channels_data: list) -> bool:
    """
    حفظ كاش القنوات المخزونة لكل Tenant كـ String بصيغة JSON مع تعيين TTL صارم.
    """
    key = f"tenant:{telegram_account_id}:channels"
    try:
        serialized_data = json.dumps(channels_data)
        # تنفيذ العملية تعيين القيمة والـ TTL بشكل ذري (Atomic)
        await redis_client.set(key, serialized_data, ex=CHANNELS_CACHE_TTL)
        return True
    except RedisError as e:
        logger.error(f"Failed to save channels cache for tenant {telegram_account_id}: {e}")
        return False


async def get_channels_cache(telegram_account_id: int) -> list:
    """
    جلب كاش القنوات الخاص بمستأجر معين.
    """
    key = f"tenant:{telegram_account_id}:channels"
    try:
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return []
    except RedisError as e:
        logger.error(f"Failed to get channels cache for tenant {telegram_account_id}: {e}")
        return []


async def save_admin_chats_cache(telegram_account_id: int, admin_chats_data: list) -> bool:
    """
    حفظ كاش محادثات المسؤولين (Admin Chats) لكل Tenant.
    """
    key = f"tenant:{telegram_account_id}:admin_chats"
    try:
        serialized_data = json.dumps(admin_chats_data)
        await redis_client.set(key, serialized_data, ex=ADMIN_CHATS_CACHE_TTL)
        return True
    except RedisError as e:
        logger.error(f"Failed to save admin chats cache for tenant {telegram_account_id}: {e}")
        return False


async def get_admin_chats_cache(telegram_account_id: int) -> list:
    """
    جلب كاش محادثات المسؤولين لمستأجر معين.
    """
    key = f"tenant:{telegram_account_id}:admin_chats"
    try:
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return []
    except RedisError as e:
        logger.error(f"Failed to get admin chats cache for tenant {telegram_account_id}: {e}")
        return []


async def save_invite_link(telegram_account_id: int, chat_id: int, invite_link: str) -> bool:
    """
    حفظ رابط الدعوة لقناة معينة تحت حساب الـ Tenant.
    تم فصل كل رابط في مفتاح مستقل للتأكد من انقضاء الـ TTL (24 ساعة) لكل رابط بدقة،
    بدل من وضعهم في Hash موحد يصعب معه تعيين TTL لكل حقل بشكل فردي.
    """
    key = f"tenant:{telegram_account_id}:invite_link:{chat_id}"
    try:
        await redis_client.set(key, invite_link, ex=INVITE_LINKS_CACHE_TTL)
        return True
    except RedisError as e:
        logger.error(f"Failed to save invite link for tenant {telegram_account_id}, chat {chat_id}: {e}")
        return False


async def get_invite_link(telegram_account_id: int, chat_id: int) -> Optional[str]:
    """
    جلب رابط الدعوة المخزن لقناة معينة ومستأجر معين.
    """
    key = f"tenant:{telegram_account_id}:invite_link:{chat_id}"
    try:
        return await redis_client.get(key)
    except RedisError as e:
        logger.error(f"Failed to get invite link for tenant {telegram_account_id}, chat {chat_id}: {e}")
        return None


async def clear_tenant_cache(telegram_account_id: int) -> int:
    """
    مسح كافة المفاتيح والكاش التابع لمستأجر (Tenant) معين بأمان.
    تحذير هندسي: استخدام أمر KEYS * في بيئة الإنتاج محرم تماماً لأنه يحصر السيرفر (Blocking).
    البديل الاحترافي هو استخدام SCAN عبر الـ Async Iterator لمسح المفاتيح على دفعات (Batches).
    """
    match_pattern = f"tenant:{telegram_account_id}:*"
    deleted_count = 0
    batch: List[str] = []
    
    try:
        # مسح المفاتيح بشكل متتابع وغير حاصر
        async for key in redis_client.scan_iter(match=match_pattern, count=100):
            batch.append(key)
            if len(batch) >= 100:
                await redis_client.delete(*batch)
                deleted_count += len(batch)
                batch = []
        
        # مسح المتبقي من المصفوفة
        if batch:
            await redis_client.delete(*batch)
            deleted_count += len(batch)
            
        logger.info(f"Successfully cleared {deleted_count} cache keys for tenant {telegram_account_id}.")
        return deleted_count
    except RedisError as e:
        logger.error(f"Failed to clear tenant cache for {telegram_account_id}: {e}")
        return 0


# ==========================================
# 3. الـ Advanced Rate Limiter (Sliding Window)
# ==========================================

async def is_key_rate_limited(key: str, max_requests: int = 5, window_seconds: int = 60) -> bool:
    """
    حامي الموارد العامة والـ APIs من الغمر والـ Abuse (Sliding Window Rate Limiter باستخدام ZSET).
    """
    now = time.time()
    cutoff = now - window_seconds
    
    try:
        # استخدام Redis Pipeline لضمان تنفيذ كل العمليات في Network Round Trip واحدة وبسرعة قصوى
        async with redis_client.pipeline(transaction=False) as pipe:
            # 1. إزالة الطلبات القديمة التي خرجت عن نطاق النافذة الزمنية الحالية
            pipe.zremrangebyscore(key, 0, cutoff)
            # 2. إضافة الطلب الحالي بالـ Timestamp بتاعه
            pipe.zadd(key, {str(now): now})
            # 3. جلب عدد الطلبات المتبقية داخل النافذة الزمنية
            pipe.zcard(key)
            # 4. تمديد صلاحية المفتاح لضمان تنظيف الذاكرة
            pipe.expire(key, window_seconds + 10)
            
            # تنفيذ الـ Pipeline
            _, _, current_requests, _ = await pipe.execute()
            
        if current_requests > max_requests:
            logger.warning(f"Rate limit hit for key: {key}. Requests in window: {current_requests}/{max_requests}")
            return True
            
        return False
    except RedisError as e:
        # في حال حدوث خطأ في الـ Redis، بنمرر الطلب (Fail-open) عشان السيستم ما يقفش، مع تسجيل الخطأ للـ DevOps
        logger.error(f"Rate limiter error for key {key}: {e}")
        return False


async def is_rate_limited(telegram_account_id: int, max_requests: int = 5, window_seconds: int = 60) -> bool:
    """
    حامي الـ Userbots من الحظر (Sliding Window Rate Limiter باستخدام Redis Sorted Sets - ZSET).
    
    النتيجة: True لو الحساب تخطى الحد المسموح (Rate Limited)، و False لو الطلب آمن ويمكن تمريره.
    """
    key = f"tenant:{telegram_account_id}:ratelimit"
    return await is_key_rate_limited(key, max_requests, window_seconds)


async def publish_tenant_live_event(telegram_account_id: int, event_data: dict) -> bool:
    """
    بث حدث لحظي مباشر (Real-Time Live Event) للمستأجر عبر Redis Pub/Sub.
    تستمع إليها قنوات الـ SSE (Server-Sent Events) لتحديث الواجهة فورياً في أقل من 1ms.
    """
    if not telegram_account_id:
        return False
    channel = pubsub_channel(f"tenant:{telegram_account_id}:live_events")
    try:
        payload = json.dumps(event_data, ensure_ascii=False)
        await redis_client.publish(channel, payload)
        return True
    except Exception as e:
        logger.debug(f"Failed to publish live event to {channel}: {e}")
        return False


# ==========================================
# 4. كاش صيغ الإعلانات المخصصة للقنوات (Channel Custom Templates Cache)
# ==========================================

async def save_channel_custom_templates_cache(telegram_account_id: int, channel_id: int, templates: list) -> bool:
    """حفظ كاش الصيغ المخصصة لقناة معينة لسرعة الوصول الفائقة (<0.1ms) أثناء النشر."""
    key = f"tenant:{telegram_account_id}:channel_templates:{channel_id}"
    try:
        await redis_client.set(key, json.dumps(templates, ensure_ascii=False), ex=86400)
        return True
    except RedisError as e:
        logger.error(f"Failed to save channel templates cache for tenant {telegram_account_id}, channel {channel_id}: {e}")
        return False

async def get_channel_custom_templates_cache(telegram_account_id: int, channel_id: int) -> Optional[list]:
    """استرجاع كاش الصيغ المخصصة لقناة معينة إن وجد."""
    key = f"tenant:{telegram_account_id}:channel_templates:{channel_id}"
    try:
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        logger.debug(f"Failed to get channel templates cache for tenant {telegram_account_id}, channel {channel_id}: {e}")
        return None

async def clear_channel_custom_templates_cache(telegram_account_id: int, channel_id: Optional[int] = None) -> bool:
    """مسح كاش الصيغ المخصصة لقناة معينة أو لكافة قنوات المستأجر عند التعديل أو الحذف."""
    try:
        if channel_id:
            key = f"tenant:{telegram_account_id}:channel_templates:{channel_id}"
            await redis_client.delete(key)
        else:
            match_pattern = f"tenant:{telegram_account_id}:channel_templates:*"
            keys = []
            async for k in redis_client.scan_iter(match=match_pattern, count=100):
                keys.append(k)
            if keys:
                await redis_client.delete(*keys)
        return True
    except Exception as e:
        logger.error(f"Failed to clear channel templates cache for tenant {telegram_account_id}: {e}")
        return False


# ==========================================
# 5. كاش سياق القنوات وسجل عدم التكرار (Channel Context & Anti-Repetition Cache)
# ==========================================

CHANNEL_CONTEXT_CACHE_TTL = int(os.getenv("CHANNEL_CONTEXT_CACHE_TTL", 21600))  # 6 ساعات
AD_HISTORY_CACHE_TTL = int(os.getenv("AD_HISTORY_CACHE_TTL", 604800))  # 7 أيام
AD_CACHE_REDIS_OP_TIMEOUT = float(os.getenv("AD_CACHE_REDIS_OP_TIMEOUT", "0.35"))
REDIS_CIRCUIT_COOLDOWN_SECONDS = float(os.getenv("REDIS_CIRCUIT_COOLDOWN_SECONDS", "15.0"))

_redis_circuit_open_until: float = 0.0
_SENTINEL_ERR = object()


def is_redis_circuit_open() -> bool:
    """Return True if Redis recently failed and fast-fallback circuit is active."""
    return time.monotonic() < _redis_circuit_open_until


def trip_redis_circuit(cooldown_seconds: float = REDIS_CIRCUIT_COOLDOWN_SECONDS) -> None:
    """Open the fast-fallback circuit for `cooldown_seconds` after a Redis outage/timeout."""
    global _redis_circuit_open_until
    _redis_circuit_open_until = time.monotonic() + max(1.0, cooldown_seconds)


def reset_redis_circuit() -> None:
    """Close the circuit breaker (useful after recovery or in tests)."""
    global _redis_circuit_open_until
    _redis_circuit_open_until = 0.0


async def _run_ad_cache_op(coro, timeout: float = AD_CACHE_REDIS_OP_TIMEOUT):
    """
    Execute an ad-engine Redis operation under a strict short timeout and circuit breaker.
    Prevents multi-second stalls when Redis is unreachable.
    """
    if is_redis_circuit_open():
        try:
            coro.close()
        except Exception:
            pass
        return _SENTINEL_ERR
    try:
        res = await asyncio.wait_for(coro, timeout=timeout)
        reset_redis_circuit()
        return res
    except Exception as e:
        trip_redis_circuit()
        logger.debug(f"Redis ad-cache fast-fallback triggered ({type(e).__name__}): {e}")
        return _SENTINEL_ERR


async def save_channel_context_cache(
    telegram_account_id: int,
    chat_id: int,
    context_data: dict,
    ttl: int = CHANNEL_CONTEXT_CACHE_TTL,
) -> bool:
    """Cache extracted publishing-channel intelligence context per tenant and chat."""
    key = f"tenant:{telegram_account_id}:channel_ctx:{chat_id}"
    res = await _run_ad_cache_op(
        redis_client.set(key, json.dumps(context_data, ensure_ascii=False), ex=ttl)
    )
    return res is not _SENTINEL_ERR


async def get_channel_context_cache(telegram_account_id: int, chat_id: int) -> Optional[dict]:
    """Retrieve cached publishing-channel intelligence context if not expired."""
    key = f"tenant:{telegram_account_id}:channel_ctx:{chat_id}"
    data = await _run_ad_cache_op(redis_client.get(key))
    if data is _SENTINEL_ERR or not data:
        return None
    try:
        return json.loads(data)
    except Exception:
        return None


async def append_channel_ad_history_cache(
    telegram_account_id: int,
    publishing_channel_id: int,
    entry: dict,
    max_items: int = 30,
    ttl: int = AD_HISTORY_CACHE_TTL,
) -> bool:
    """Push a recent ad record into a bounded per-tenant per-channel Redis list (idempotent by event_id)."""
    key = f"tenant:{telegram_account_id}:ad_hist:{publishing_channel_id}"
    event_id = entry.get("event_id")

    async def _push():
        if event_id:
            dedup_key = f"tenant:{telegram_account_id}:ad_hist_seen:{publishing_channel_id}:{event_id}"
            was_new = await redis_client.set(dedup_key, "1", ex=min(ttl, 3600), nx=True)
            if not was_new:
                return True
        payload = json.dumps(entry, ensure_ascii=False)
        async with redis_client.pipeline(transaction=False) as pipe:
            pipe.lpush(key, payload)
            pipe.ltrim(key, 0, max_items - 1)
            pipe.expire(key, ttl)
            await pipe.execute()
        return True

    res = await _run_ad_cache_op(_push())
    return res is not _SENTINEL_ERR


async def get_channel_ad_history_cache(
    telegram_account_id: int,
    publishing_channel_id: int,
    limit: int = 25,
) -> List[dict]:
    """Retrieve recent ad publication history for a publishing channel."""
    key = f"tenant:{telegram_account_id}:ad_hist:{publishing_channel_id}"
    raw_items = await _run_ad_cache_op(redis_client.lrange(key, 0, max(0, limit - 1)))
    if raw_items is _SENTINEL_ERR or not raw_items:
        return []
    parsed: List[dict] = []
    for item in raw_items:
        try:
            parsed.append(json.loads(item))
        except Exception:
            continue
    return parsed




