"""
MPME Connect — Notifications temps réel (Pilier 3)
====================================================
Alerte les MPME quand :
- Une offre change (taux, montant, conditions)
- Une nouvelle offre est disponible
- Leur profil devient éligible à une offre (après progression)

Notifications trilingues FR/Fon/Yoruba, envoyées par SMS via Africa's Talking.
"""

from typing import Optional


# ─────────────────────────────────────────────
# GÉNÉRATION DE NOTIFICATIONS TRILINGUES
# ─────────────────────────────────────────────

def generate_change_notification(change: dict) -> dict:
    """
    Génère une notification trilingue pour un changement d'offre.

    Args:
        change: dict avec type, offer_id, institution, field, old_value, new_value

    Returns:
        dict avec text, text_fon, text_yoruba, sms_text
    """
    change_type = change.get("type", "")
    institution = change.get("institution", "")
    offer_id = change.get("offer_id", "")

    if change_type == "taux_change":
        return _notify_taux_change(change)
    elif change_type == "montant_change":
        return _notify_montant_change(change)
    elif change_type == "offer_added":
        return _notify_new_offer(change)
    elif change_type == "offer_deleted":
        return _notify_offer_removed(change)
    elif change_type == "offer_updated":
        return _notify_offer_updated(change)
    else:
        return {
            "text": f"Mise à jour des offres de crédit chez {institution}.",
            "text_fon": f"Akwɛ̀ jè sín xó yɔ́yɔ́ ɖé ɖo {institution}.",
            "text_yoruba": f"Ìròyìn tuntun nípa owó àyànfúnni ní {institution}.",
            "sms_text": f"MPME Connect: Mise à jour chez {institution}. Consultez l'app.",
        }


def _notify_taux_change(change: dict) -> dict:
    """Notification de changement de taux."""
    inst = change["institution"]
    old = change.get("old_value", "?")
    new = change.get("new_value", "?")
    field = change.get("field", "")

    if isinstance(new, (int, float)) and isinstance(old, (int, float)) and new < old:
        # Baisse de taux — bonne nouvelle !
        return {
            "type": "good_news",
            "text": f"🟢 Bonne nouvelle ! {inst} a baissé son taux de {old}% à {new}%. "
                    f"Vérifiez si vous êtes éligible.",
            "text_fon": f"🟢 Xó ɖagbe! {inst} ɖè taux tɔn kpò sín {old}% wá {new}%. "
                        f"Kpɔ́n ɖɔ a sixu mɔ akwɛ̀ jè ɔ à.",
            "text_yoruba": f"🟢 Ìròyìn dáradára! {inst} ti dín ìdiyele rẹ̀ láti {old}% sí {new}%. "
                          f"Ṣàyẹ̀wò bóyá o lè gba owó yìí.",
            "sms_text": f"MPME Connect: {inst} baisse taux {old}%->{new}%! Verifiez votre eligibilite sur l'app.",
            "sms_text_fon": f"MPME Connect: {inst} ɖè taux kpo sin {old}% wa {new}%! Kpon app o.",
        }
    else:
        # Hausse ou changement neutre
        return {
            "type": "info",
            "text": f"ℹ️ {inst} a modifié son taux : {old}% → {new}%.",
            "text_fon": f"ℹ️ {inst} ɖyɔ taux tɔn : {old}% → {new}%.",
            "text_yoruba": f"ℹ️ {inst} ti yí ìdiyele rẹ̀ padà: {old}% → {new}%.",
            "sms_text": f"MPME Connect: {inst} nouveau taux {new}%. Consultez l'app.",
        }


def _notify_montant_change(change: dict) -> dict:
    """Notification de changement de montant."""
    inst = change["institution"]
    old = change.get("old_value", 0)
    new = change.get("new_value", 0)

    old_fmt = _format_fcfa(old)
    new_fmt = _format_fcfa(new)

    if isinstance(new, (int, float)) and isinstance(old, (int, float)) and new > old:
        return {
            "type": "good_news",
            "text": f"🟢 {inst} augmente le plafond de crédit : {old_fmt} → {new_fmt}.",
            "text_fon": f"🟢 {inst} dó akwɛ̀ jè ɔ sín dogǎn jí : {old_fmt} → {new_fmt}.",
            "text_yoruba": f"🟢 {inst} ti gbé iye owó tí a lè yá ga síi: {old_fmt} → {new_fmt}.",
            "sms_text": f"MPME Connect: {inst} augmente plafond a {new_fmt}! Consultez l'app.",
        }
    else:
        return {
            "type": "info",
            "text": f"ℹ️ {inst} a modifié le montant maximum : {old_fmt} → {new_fmt}.",
            "text_fon": f"ℹ️ {inst} ɖyɔ akwɛ̀ ɔ sín dogǎn : {old_fmt} → {new_fmt}.",
            "text_yoruba": f"ℹ️ {inst} ti yí iye owó padà: {old_fmt} → {new_fmt}.",
            "sms_text": f"MPME Connect: {inst} montant max {new_fmt}. Consultez l'app.",
        }


def _notify_new_offer(change: dict) -> dict:
    """Notification de nouvelle offre."""
    inst = change.get("institution", "")
    return {
        "type": "new_offer",
        "text": f"🆕 Nouvelle offre de crédit disponible chez {inst} ! "
                f"Consultez le catalogue pour voir les conditions.",
        "text_fon": f"🆕 Akwɛ̀ jè yɔ́yɔ́ ɖé tɔ́n ɖo {inst} ! "
                    f"Kpɔ́n catalogue ɔ nú a na mɔ nǔ e è byɔ lɛ.",
        "text_yoruba": f"🆕 Owó àyànfúnni tuntun wà ní {inst} ! "
                      f"Wo àkójọ owó láti mọ àwọn ìpinnu.",
        "sms_text": f"MPME Connect: Nouvelle offre chez {inst}! Consultez l'app.",
        "sms_text_fon": f"MPME Connect: Akwe je yoyo do {inst}! Kpon app o.",
    }


def _notify_offer_removed(change: dict) -> dict:
    """Notification de suppression d'offre."""
    inst = change.get("institution", "")
    return {
        "type": "offer_removed",
        "text": f"⚠️ Une offre de {inst} n'est plus disponible. "
                f"D'autres options existent — consultez le catalogue.",
        "text_fon": f"⚠️ Akwɛ̀ jè ɖé sín {inst} sɔ́ ɖo ǎ. "
                    f"Amɔ̌ akwɛ̀ jè ɖěvo lɛ kpo ɖo — kpɔ́n catalogue ɔ.",
        "text_yoruba": f"⚠️ Owó àyànfúnni kan láti {inst} kò sí mọ́. "
                      f"Ṣùgbọ́n àwọn mìíràn wà — wo àkójọ owó.",
        "sms_text": f"MPME Connect: Offre {inst} retiree. D'autres options sur l'app.",
    }


def _notify_offer_updated(change: dict) -> dict:
    """Notification de mise à jour d'offre."""
    inst = change.get("institution", "")
    return {
        "type": "offer_updated",
        "text": f"🔄 Les conditions de crédit chez {inst} ont été mises à jour. "
                f"Vérifiez votre éligibilité.",
        "text_fon": f"🔄 Akwɛ̀ jè sín nǔ byɔ́byɔ́ lɛ ɖyɔ ɖo {inst}. "
                    f"Kpɔ́n ɖɔ é kpó sɔgbe xá we à.",
        "text_yoruba": f"🔄 Àwọn ìpinnu owó àyànfúnni ní {inst} ti yí padà. "
                      f"Ṣàyẹ̀wò bóyá o ṣì lè gba.",
        "sms_text": f"MPME Connect: Conditions modifiees chez {inst}. Verifiez sur l'app.",
    }


def generate_eligibility_notification(
    user_name: str,
    offer_name: str,
    institution: str,
    reason: str = "score_increase",
) -> dict:
    """
    Notification quand un utilisateur devient éligible à une offre.
    Ex: après progression de score, obtention IFU, etc.
    """
    if reason == "score_increase":
        return {
            "type": "eligibility",
            "text": f"🎉 {user_name}, votre score a augmenté ! Vous êtes maintenant "
                    f"éligible à {offer_name} ({institution}).",
            "text_fon": f"🎉 {user_name}, score towe dó jǐ! Dìn ɔ a sixu byɔ́ "
                        f"{offer_name} ({institution}).",
            "text_yoruba": f"🎉 {user_name}, score rẹ ti ga síi! O lè béèrè fún "
                          f"{offer_name} ({institution}) báyìí.",
            "sms_text": f"MPME Connect: {user_name}, vous etes eligible a {offer_name} ({institution})!",
        }
    elif reason == "ifu_obtained":
        return {
            "type": "eligibility",
            "text": f"🎉 {user_name}, votre IFU ouvre de nouvelles portes ! "
                    f"Vous pouvez maintenant accéder à {offer_name} ({institution}).",
            "text_fon": f"🎉 {user_name}, IFU towe hun ali yɔ́yɔ́ lɛ! "
                        f"A sixu mɔ {offer_name} ({institution}) dìn.",
            "text_yoruba": f"🎉 {user_name}, IFU rẹ ti ṣí ilẹ̀kùn tuntun! "
                          f"O lè gba {offer_name} ({institution}) báyìí.",
            "sms_text": f"MPME Connect: IFU obtenu! Eligible a {offer_name} ({institution}).",
        }
    else:
        return {
            "type": "eligibility",
            "text": f"🎉 {user_name}, nouvelle opportunité : {offer_name} ({institution}) "
                    f"est accessible pour vous.",
            "text_fon": f"🎉 {user_name}, ali yɔ́yɔ́ : a sixu mɔ {offer_name} ({institution}).",
            "text_yoruba": f"🎉 {user_name}, àǹfààní tuntun: {offer_name} ({institution}) "
                          f"wà fún ẹ.",
            "sms_text": f"MPME Connect: {offer_name} ({institution}) est accessible pour vous!",
        }


def build_digest(changes: list) -> dict:
    """
    Construit un résumé périodique (hebdomadaire) des changements.
    Envoyé à tous les utilisateurs inscrits.
    """
    if not changes:
        return {
            "text": "Aucun changement cette semaine dans les offres de crédit.",
            "text_fon": "Nǔ ɖebǔ ma ɖyɔ ɖo akwɛ̀ jè lɛ mɛ ɖo aklúnɔzán elɔ mɛ ǎ.",
            "text_yoruba": "Kò sí ìyípadà kankan nínú àwọn owó àyànfúnni ní ọ̀sẹ̀ yìí.",
            "sms_text": "MPME Connect: Aucun changement cette semaine.",
        }

    good_news = [c for c in changes if c.get("type") == "good_news"]
    new_offers = [c for c in changes if c.get("type") == "new_offer"]

    summary_parts = []
    summary_parts_fon = []
    summary_parts_yoruba = []

    if new_offers:
        n = len(new_offers)
        insts = ", ".join(set(c.get("institution", "") for c in new_offers))
        summary_parts.append(f"{n} nouvelle(s) offre(s) : {insts}")
        summary_parts_fon.append(f"Akwɛ̀ jè yɔ́yɔ́ {n} : {insts}")
        summary_parts_yoruba.append(f"Owó tuntun {n} : {insts}")

    if good_news:
        n = len(good_news)
        summary_parts.append(f"{n} baisse(s) de taux")
        summary_parts_fon.append(f"Taux ɖé kpò {n}")
        summary_parts_yoruba.append(f"Ìdínkù ìdiyele {n}")

    other = len(changes) - len(good_news) - len(new_offers)
    if other > 0:
        summary_parts.append(f"{other} autre(s) mise(s) à jour")
        summary_parts_fon.append(f"Nǔ ɖěvo {other} ɖyɔ")
        summary_parts_yoruba.append(f"Ìyípadà mìíràn {other}")

    return {
        "text": f"📊 Résumé hebdo : {'. '.join(summary_parts)}. Consultez l'app !",
        "text_fon": f"📊 Aklúnɔzán ɔ sín xó : {'. '.join(summary_parts_fon)}. Kpɔ́n app ɔ!",
        "text_yoruba": f"📊 Àkópọ̀ ọ̀sẹ̀: {'. '.join(summary_parts_yoruba)}. Wo app!",
        "sms_text": f"MPME Connect hebdo: {'. '.join(summary_parts)}. Ouvrez l'app!",
        "changes_count": len(changes),
    }


def _format_fcfa(amount) -> str:
    """Formate un montant en FCFA."""
    if isinstance(amount, (int, float)):
        return f"{int(amount):,} FCFA".replace(",", " ")
    return str(amount)
