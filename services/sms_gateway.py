"""
MPME Connect — Gateway SMS/USSD via Africa's Talking
=====================================================
Intégration avec Africa's Talking pour envoyer/recevoir des SMS
et gérer les sessions USSD au Bénin.

Config requise (variables d'environnement) :
    AT_API_KEY=your_api_key
    AT_USERNAME=your_username  (sandbox ou production)
    AT_SENDER_ID=MPME          (optionnel, shortcode ou sender ID)
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ─── Config ───
AT_API_KEY = os.getenv("AT_API_KEY", "")
AT_USERNAME = os.getenv("AT_USERNAME", "sandbox")
AT_SENDER_ID = os.getenv("AT_SENDER_ID", "MPME")
AT_USSD_CODE = os.getenv("AT_USSD_CODE", "*384*1234#")

# Import conditionnel — ne plante pas si le SDK n'est pas installé
_sms_client = None
_ussd_available = False

try:
    import africastalking
    africastalking.initialize(AT_USERNAME, AT_API_KEY)
    _sms_client = africastalking.SMS
    _ussd_available = True
    logger.info("Africa's Talking SDK initialisé")
except ImportError:
    logger.warning(
        "SDK Africa's Talking non installé. "
        "Installez avec : pip install africastalking. "
        "Mode simulation activé."
    )
except Exception as e:
    logger.warning(f"Erreur init Africa's Talking : {e}. Mode simulation activé.")


def send_sms(to: str, message: str) -> dict:
    """
    Envoie un SMS via Africa's Talking.

    Args:
        to: numéro du destinataire (format +229XXXXXXXX)
        message: texte du SMS (max 160 chars pour 1 SMS, jusqu'à 918 pour SMS long)

    Returns:
        dict avec status et détails
    """
    # Valider le numéro
    to = _normalize_phone(to)
    if not to:
        return {"status": "error", "message": "Numéro invalide"}

    # Tronquer si trop long (3 SMS max = 459 chars en mode concaténé)
    if len(message) > 459:
        message = message[:456] + "..."

    if _sms_client and AT_API_KEY:
        try:
            # En sandbox, pas de sender_id
            send_kwargs = {"message": message, "recipients": [to]}
            if AT_USERNAME != "sandbox" and AT_SENDER_ID:
                send_kwargs["sender_id"] = AT_SENDER_ID
            response = _sms_client.send(**send_kwargs)
            logger.info(f"SMS envoyé à {to}: {response}")
            return {
                "status": "sent",
                "to": to,
                "message_length": len(message),
                "sms_count": (len(message) // 160) + 1,
                "provider_response": response,
            }
        except Exception as e:
            logger.error(f"Erreur envoi SMS à {to}: {e}")
            return {"status": "error", "message": str(e)}
    else:
        # Mode simulation
        logger.info(f"[SIMULATION] SMS à {to}: {message[:80]}...")
        return {
            "status": "simulated",
            "to": to,
            "message": message,
            "message_length": len(message),
            "sms_count": (len(message) // 160) + 1,
            "note": "Africa's Talking non configuré — SMS simulé",
        }


def format_ussd_response(text: str, is_end: bool = False) -> str:
    """
    Formate une réponse USSD selon le protocole Africa's Talking.

    Africa's Talking attend :
    - "CON texte" pour continuer la session (attendre input)
    - "END texte" pour terminer la session

    Args:
        text: texte à afficher
        is_end: True si c'est la dernière réponse (fin de session)
    """
    prefix = "END" if is_end else "CON"
    return f"{prefix} {text}"


def _normalize_phone(phone: str) -> Optional[str]:
    """Normalise un numéro béninois au format +229XXXXXXXX."""
    if not phone:
        return None

    # Nettoyer
    phone = phone.strip().replace(" ", "").replace("-", "")

    # Déjà au format international
    if phone.startswith("+229") and len(phone) == 12:
        return phone

    # Format local béninois (8 chiffres)
    if len(phone) == 8 and phone.isdigit():
        return f"+229{phone}"

    # Format 229XXXXXXXX sans +
    if phone.startswith("229") and len(phone) == 11:
        return f"+{phone}"

    # Format 00229XXXXXXXX
    if phone.startswith("00229") and len(phone) == 13:
        return f"+{phone[2:]}"

    # Accepter tel quel si ça commence par +
    if phone.startswith("+") and len(phone) >= 10:
        return phone

    return None


# ─── Sessions USSD en mémoire ───
# En production, utiliser Redis ou une base de données
_ussd_sessions: dict[str, dict] = {}


def get_ussd_session(session_id: str) -> dict:
    """Récupère ou crée une session USSD."""
    if session_id not in _ussd_sessions:
        _ussd_sessions[session_id] = {
            "step": 0,
            "answers": [],
        }
    return _ussd_sessions[session_id]


def update_ussd_session(session_id: str, step: int, answers: list):
    """Met à jour une session USSD."""
    _ussd_sessions[session_id] = {
        "step": step,
        "answers": answers,
    }


def clear_ussd_session(session_id: str):
    """Supprime une session USSD."""
    _ussd_sessions.pop(session_id, None)
