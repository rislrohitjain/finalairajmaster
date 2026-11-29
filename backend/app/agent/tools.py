import logging
import re
import unicodedata
from typing import List, Dict, Any, Optional
from sqlalchemy import select, or_, func, text
from app.db.session import AsyncSessionLocal
from app.db.models import (
    State, Division, District, SubDivision, TehsilBlock,
    GramPanchayat, PanchayatWard, Village, UrbanLocalBody, UrbanWard,
    Pincode
)

logger = logging.getLogger(__name__)

NAME_ALIASES = {
    "balotra": ["balotra", "balotara", "बालोतरा"],
    "balotara": ["balotara", "balotra", "बालोतरा"],
    "didwana": ["didwana", "didwana-kuchaman", "deedwana", "डीडवाना"],
    "kuchaman": ["kuchaman", "didwana-kuchaman", "कुचामन"],
    "neemkathana": ["neem ka thana", "neemkathana", "नीम का थाना"],
    "neem ka thana": ["neem ka thana", "neemkathana", "नीम का थाना"],
    "kotputli": ["kotputli", "kotputli-behror", "कोटपूतली"],
    "behror": ["behror", "kotputli-behror", "बहरोड़"],
    "khairthal": ["khairthal", "khairthal-tijara", "खैरथल"],
    "tijara": ["tijara", "khairthal-tijara", "तिजारा"],
    "chittor": ["chittorgarh", "chittaurgarh", "चित्तौड़गढ़"],
    "chittorgarh": ["chittorgarh", "chittaurgarh", "चित्तौड़गढ़"],
    "chittaurgarh": ["chittorgarh", "chittaurgarh", "चित्तौड़गढ़"],
    "jalore": ["jalore", "jalor", "जालौर"],
    "jalor": ["jalore", "jalor", "जालौर"],
    "ganganagar": ["sri ganganagar", "ganganagar", "श्रीगंगानगर"],
    "sri ganganagar": ["sri ganganagar", "ganganagar", "श्रीगंगानगर"],
    "sawaimadhopur": ["sawai madhopur", "सवाई माधोपुर"],
    "sawai madhopur": ["sawai madhopur", "सवाई माधोपुर"],
    "anupgarh": ["anupgarh", "अनूपगढ़"],
    "phalodi": ["phalodi", "फलोदी"],
    "salumbar": ["salumbar", "salumber", "सलूंबर"],
    "shahpura": ["shahpura", "शाहपुरा"],
    "kekri": ["kekri", "केकड़ी"],
    "beawar": ["beawar", "ब्यावर"],
    "dudu": ["dudu", "दूदू"]
}

STOP_WORDS = {
    "what", "where", "which", "tell", "about", "details", "the", "and", "under", "rajasthan",
    "administrative", "lineage", "hierarchy", "information", "village", "tehsil", "district",
    "division", "block", "panchayat", "samiti", "urban", "body", "city", "give", "show", "is",
    "of", "in", "to", "for", "with", "does", "belong", "covers", "head", "heads", "who", "are", "name",
    "names", "corporation", "municipal", "council", "local", "me", "how", "many", "all", "list",
    "comes", "come", "fall", "falls", "role", "duties", "jurisdiction", "officials", "official",
    "collector", "collectorate", "pramukh", "tehsildar", "bdo", "sarpanch", "patwari", "commissioner",
    "sdm", "sdo", "board", "area", "town", "circle", "revenue",
    "pincode", "pin", "code", "postal", "post", "office", "zip",
    # Hindi stop words
    "क्या", "कहाँ", "कौन", "किस", "किसे", "कितने", "बताएं", "बताओ", "की", "का", "के", "में",
    "है", "हैं", "आता", "आती", "आते", "पड़ता", "पड़ती", "गांव", "तहसील", "जिला", "संभाग",
    "उपखंड", "ब्लॉक", "पंचायत", "समिति", "नगर", "निगम", "परिषद", "पालिका", "प्रशासनिक",
    "वंशावली", "पदानुक्रम", "विवरण", "जानकारी", "अधिकार", "क्षेत्र", "अध्यक्ष", "प्रधान",
    "पिनकोड", "डाक", "और", "दें", "दे", "गाँव", "ग्राम", "पर", "से", "को", "ने", "वाले", "वाली"
}

async def _build_pincode_result(session, p_item: Pincode, matched_locality: Optional[str] = None) -> Dict[str, Any]:
    dist = None
    div = None
    tb = None
    ulb = None
    gp = None

    if p_item.district_id:
        dist = (await session.execute(select(District).where(District.id == p_item.district_id))).scalar_one_or_none()
    if p_item.division_id:
        div = (await session.execute(select(Division).where(Division.id == p_item.division_id))).scalar_one_or_none()
    elif dist and dist.division_id:
        div = (await session.execute(select(Division).where(Division.id == dist.division_id))).scalar_one_or_none()
    if p_item.tehsil_block_id:
        tb = (await session.execute(select(TehsilBlock).where(TehsilBlock.id == p_item.tehsil_block_id))).scalar_one_or_none()
    if p_item.ulb_id:
        ulb = (await session.execute(select(UrbanLocalBody).where(UrbanLocalBody.id == p_item.ulb_id))).scalar_one_or_none()
    if p_item.gram_panchayat_id:
        gp = (await session.execute(select(GramPanchayat).where(GramPanchayat.id == p_item.gram_panchayat_id))).scalar_one_or_none()

    meta = p_item.metadata_json if isinstance(p_item.metadata_json, dict) else {}
    offices_str = meta.get("offices") or ""
    localities_str = meta.get("localities") or meta.get("locality") or ""
    subdist_name = meta.get("subdistrict") or meta.get("tehsil_or_zone") or (tb.name_en if tb else None)
    total_offices = meta.get("total_offices") or (len([o for o in offices_str.split(",") if o.strip()]) if offices_str else 0)
    total_localities = meta.get("total_localities") or 0

    # Enrich from raj_masters.pincode_localities if available
    rm_offices: List[str] = []
    rm_localities: List[str] = []
    try:
        rm_res = await session.execute(
            text("""
                SELECT DISTINCT office_name, locality_name, subdist_name, district_name
                FROM raj_masters.pincode_localities
                WHERE pincode = :pin
                ORDER BY office_name, locality_name
                LIMIT 100
            """),
            {"pin": p_item.pincode}
        )
        rm_rows = rm_res.mappings().all()
        if rm_rows:
            seen_o = set()
            seen_l = set()
            for r in rm_rows:
                o_nm = (r["office_name"] or "").strip()
                l_nm = (r["locality_name"] or "").strip()
                if o_nm and o_nm not in seen_o:
                    seen_o.add(o_nm)
                    rm_offices.append(o_nm)
                if l_nm and l_nm not in seen_l:
                    seen_l.add(l_nm)
                    rm_localities.append(l_nm)
            if not subdist_name and rm_rows[0].get("subdist_name"):
                subdist_name = rm_rows[0]["subdist_name"]
    except Exception:
        pass

    final_offices = offices_str or ", ".join(rm_offices)
    final_localities = localities_str or ", ".join(rm_localities[:40])
    if not total_offices and rm_offices:
        total_offices = len(rm_offices)
    if not total_localities and rm_localities:
        total_localities = len(rm_localities)

    dist_name = dist.name_en if dist else (meta.get("district") or "Rajasthan")
    div_name = div.name_en if div else (meta.get("division") or "Rajasthan")
    tehsil_name = tb.name_en if tb else subdist_name

    area_label = p_item.city_or_village
    if matched_locality and matched_locality.lower() not in area_label.lower():
        area_label = f"{matched_locality} — {area_label}"

    lineage = {
        "state": "Rajasthan",
        "division": div_name,
        "district": dist_name,
        "tehsil_or_block": tehsil_name,
        "ulb": ulb.name_en if ulb else None,
        "gram_panchayat": gp.name_en if gp else None,
        "area_or_village": area_label,
        "pincode": p_item.pincode,
        "offices": final_offices[:500] if final_offices else None,
        "total_offices": total_offices or None,
    }
    breadcrumbs = [x for x in [
        "Rajasthan",
        div_name if div_name != "Rajasthan" else None,
        dist_name if dist_name != "Rajasthan" else None,
        tehsil_name,
        lineage.get("ulb") or lineage.get("gram_panchayat"),
        f"Pincode {p_item.pincode}"
    ] if x]

    return {
        "matched": True,
        "entity_type": "Pincode",
        "entity_name": f"Pincode {p_item.pincode} ({area_label})",
        "lineage": lineage,
        "breadcrumbs": breadcrumbs,
        "details": {
            "pincode": p_item.pincode,
            "city_or_village": area_label,
            "district": dist_name,
            "division": div_name,
            "tehsil": tehsil_name,
            "subdistrict": subdist_name,
            "ulb": ulb.name_en if ulb else None,
            "gram_panchayat": gp.name_en if gp else None,
            "offices": final_offices,
            "localities": final_localities,
            "total_offices": total_offices,
            "total_localities": total_localities,
            "postal_circle": meta.get("circle") or "Rajasthan Postal Circle",
            "zila_pramukh": dist.zila_pramukh if dist else None,
            "collectorate": dist.collectorate_details if dist else None,
        },
        "raw_matches": []
    }

async def _lookup_geographic_hierarchy_impl(query: str) -> Dict[str, Any]:
    clean_query = query.strip()
    digits = re.findall(r"\b\d{6}\b", clean_query) # 6 digit pincode

    result: Dict[str, Any] = {
        "matched": False,
        "entity_type": None,
        "entity_name": None,
        "lineage": {},
        "breadcrumbs": [],
        "details": {},
        "raw_matches": []
    }

    async with AsyncSessionLocal() as session:
        # 1. Exact 6-digit Pincode Search
        if digits:
            pin = digits[0]
            stmt = select(Pincode).where(Pincode.pincode == pin).limit(5)
            pin_rows = (await session.execute(stmt)).scalars().all()
            if pin_rows:
                return await _build_pincode_result(session, pin_rows[0])

            # Fallback check in raj_masters.pincode_localities if not in public.pincodes
            try:
                rm_row = (await session.execute(
                    text("SELECT pincode, office_name, locality_name, subdist_name, district_name FROM raj_masters.pincode_localities WHERE pincode = :pin LIMIT 1"),
                    {"pin": pin}
                )).mappings().first()
                if rm_row:
                    temp_pin = Pincode(
                        pincode=pin,
                        city_or_village=rm_row.get("locality_name") or rm_row.get("office_name") or pin,
                        metadata_json={
                            "district": rm_row.get("district_name"),
                            "subdistrict": rm_row.get("subdist_name"),
                            "offices": rm_row.get("office_name"),
                        }
                    )
                    return await _build_pincode_result(session, temp_pin)
            except Exception:
                pass

        # 2. Check for State-Level, Division-Overview, or Districts-List Specific Queries
        q_lower = clean_query.lower()

        is_direct_count = bool(
            re.search(r"\b(?:count|number\s+of|how\s+many|total\s+(?:number|count)?|kitne|kitni|sankhya)\b", q_lower)
            or any(w in q_lower for w in ["संख्या", "कितने", "कितनी"])
        )
        explicit_list_request = bool(
            re.search(r"\b(?:list|name|names|naam|which|kaun|kaun\s*se|kaunsi|show\s+all)\b", q_lower)
            or any(w in q_lower for w in ["नाम", "सूची", "बताएं", "दिखाएं", "कौन"])
        )
        is_single_count_intent = is_direct_count and not explicit_list_request
        has_division_word = any(w in q_lower for w in ["division", "divisions", "sambhag", "संभाग"])
        has_district_word = any(w in q_lower for w in ["district", "districts", "जिला", "जिले", "zila", "zile"])
        has_explicit_named_division = bool(
            re.search(r"\b[a-z]+\s+(?:division|sambhag)\b", q_lower)
            or re.search(r"[\u0900-\u097F]+\s+संभाग", q_lower)
        )

        # Direct State-level single-value count queries (divisions or districts in Rajasthan)
        if is_single_count_intent and not has_explicit_named_division:
            if has_division_word and not has_district_word:
                div_cnt = (await session.execute(select(func.count(Division.id)))).scalar() or 10
                result["matched"] = True
                result["entity_type"] = "State"
                result["entity_name"] = "Rajasthan"
                result["lineage"] = {"state": "Rajasthan", "divisions_count": div_cnt}
                result["breadcrumbs"] = ["Rajasthan", f"{div_cnt} Divisions"]
                result["details"] = {
                    "direct_count_query": True,
                    "count_target": "divisions",
                    "count_value": div_cnt,
                    "count_scope": "Rajasthan",
                }
                return result

            if has_district_word and ("rajasthan" in q_lower or "राजस्थान" in q_lower):
                dist_cnt = (await session.execute(select(func.count(District.id)))).scalar() or 50
                result["matched"] = True
                result["entity_type"] = "State"
                result["entity_name"] = "Rajasthan"
                result["lineage"] = {"state": "Rajasthan", "districts_count": dist_cnt}
                result["breadcrumbs"] = ["Rajasthan", f"{dist_cnt} Districts"]
                result["details"] = {
                    "direct_count_query": True,
                    "count_target": "districts",
                    "count_value": dist_cnt,
                    "count_scope": "Rajasthan",
                }
                return result

        # Check for list/overview of districts (skip if single-count query or explicit division query)
        is_district_list_query = (
            not is_single_count_intent
            and not has_explicit_named_division
            and (
                (
                    has_district_word and
                    any(w in q_lower for w in ["list", "name", "names", "10", "ten", "all", "naam", "नाम", "सूची", "बताएं", "बताओ", "दिखाएं"])
                ) or any(phrase in q_lower for phrase in [
                    "districts of rajasthan", "districts in rajasthan", "rajasthan districts",
                    "10 districts", "ten districts", "districts name", "district names"
                ])
            )
        )

        if is_district_list_query:
            stmt = (
                select(District, Division)
                .outerjoin(Division, District.division_id == Division.id)
                .order_by(District.id)
            )
            rows = (await session.execute(stmt)).all()
            districts_list = []
            for d, div in rows:
                districts_list.append({
                    "name_en": d.name_en,
                    "name_hi": d.name_hi,
                    "division": div.name_en if div else "Rajasthan",
                    "zila_pramukh": d.zila_pramukh,
                    "collectorate": d.collectorate_details,
                    "lgd_code": d.lgd_code
                })

            result["matched"] = True
            result["entity_type"] = "DistrictsList"
            result["entity_name"] = "Districts of Rajasthan"
            result["breadcrumbs"] = ["Rajasthan", "10 Divisions", "50 Districts"]
            result["lineage"] = {
                "state": "Rajasthan",
                "divisions_count": 10,
                "districts_count": len(districts_list)
            }
            result["details"] = {
                "districts": districts_list,
                "total_count": len(districts_list),
                "requested_10": True
            }
            return result

        if any(term in q_lower for term in ["secretariat", "chief secretary", "governance", "all 10 divisions", "list the administrative divisions", "divisions of rajasthan", "10 divisions", "ten divisions"]):
            st = (await session.execute(select(State).where(State.id == 1))).scalar_one_or_none()
            all_divs = (await session.execute(select(Division))).scalars().all()
            all_dist = (await session.execute(select(District))).scalars().all()

            result["matched"] = True
            result["entity_type"] = "State"
            result["entity_name"] = "Rajasthan"
            result["lineage"] = {
                "state": "Rajasthan",
                "divisions_count": len(all_divs),
                "districts_count": len(all_dist)
            }
            result["breadcrumbs"] = ["Rajasthan", "10 Administrative Divisions"]
            result["details"] = {
                "state_english": "Rajasthan",
                "state_hindi": "राजस्थान",
                "chief_secretary": st.chief_secretary if st else "Chief Secretary, Government of Rajasthan",
                "governance_details": st.governance_details if st else "Government Secretariat, Jaipur",
                "divisions": [d.name_en for d in all_divs],
                "districts_count": len(all_dist),
                "lgd_code": 8
            }
            return result

        # 3. Extract candidate entities from natural language text
        raw_words = [w for w in re.split(r"[ ,?.!]+", clean_query) if len(w) >= 2]
        candidates = [w for w in raw_words if w.lower() not in STOP_WORDS and len(w) >= 2]

        terms_to_try = []
        # 3-word and 2-word sliding phrases first (preserves multi-word village/place names even with district prefix/suffix)
        if len(candidates) >= 3:
            for i in range(len(candidates) - 2):
                phr3 = " ".join(candidates[i:i+3])
                if phr3 not in terms_to_try:
                    terms_to_try.append(phr3)
        if len(candidates) >= 2:
            for i in range(len(candidates) - 1):
                phr2 = " ".join(candidates[i:i+2])
                if phr2 not in terms_to_try:
                    terms_to_try.append(phr2)
        for c in candidates:
            if len(c) >= 3 and c not in terms_to_try:
                terms_to_try.append(c)

        for c in list(candidates):
            c_low = c.lower()
            if c_low in NAME_ALIASES:
                for alt in NAME_ALIASES[c_low]:
                    if alt not in terms_to_try:
                        terms_to_try.append(alt)

        if not terms_to_try:
            terms_to_try = [clean_query]

        is_pincode_intent = any(k in q_lower for k in ["pincode", "pin code", "postal", "post office", "पिनकोड", "डाक"])
        is_gp_intent = (
            any(k in q_lower for k in ["gram panchayat", "ग्राम पंचायत"])
            or (
                any(k in q_lower for k in ["panchayat", "sarpanch", "पंचायत", "सरपंच"])
                and not any(k in q_lower for k in ["samiti", "समिति", "village", "gaon", "गांव", "गाँव"])
            )
        )
        is_block_intent = any(k in q_lower for k in ["block", "panchayat samiti", "bdo", "ब्लॉक", "पंचायत समिति"])
        is_tehsil_intent = any(k in q_lower for k in ["tehsil", "tehsildar", "तहसील"])
        is_village_intent = any(k in q_lower for k in [
            "village", "gaon", "गाँव", "गांव", "ग्राम", "patwar", "patwari", "पटवार", "पटवारी",
            "gram panchayat", "panchayat", "sarpanch", "सरपंच", "पंचायत", "ilr", "lgd"
        ])
        context_tokens = [c.lower() for c in candidates if len(c) >= 3]

        async def _build_village_result(v: Village, other_matches: Optional[List[str]] = None) -> Dict[str, Any]:
            dist = (await session.execute(select(District).where(District.id == v.district_id))).scalar_one_or_none() if v.district_id else None
            div = (await session.execute(select(Division).where(Division.id == dist.division_id))).scalar_one_or_none() if dist and dist.division_id else None
            tb = (await session.execute(select(TehsilBlock).where(TehsilBlock.id == v.tehsil_block_id))).scalar_one_or_none() if v.tehsil_block_id else None
            gp = (await session.execute(select(GramPanchayat).where(GramPanchayat.id == v.gram_panchayat_id))).scalar_one_or_none() if v.gram_panchayat_id else None

            meta = v.metadata_json if isinstance(v.metadata_json, dict) else {}
            raw_meta = meta.get("raw") if isinstance(meta.get("raw"), dict) else {}

            div_name = (div.name_en if div else None) or meta.get("division") or raw_meta.get("DIVISION_ENG")
            dist_name = (dist.name_en if dist else None) or meta.get("district") or raw_meta.get("DISTRICT_ENG")
            tehsil_name = meta.get("tehsil") or raw_meta.get("TEHSIL_ENG") or (tb.name_en if tb else None)
            block_name = meta.get("block") or raw_meta.get("BLOCK_ENG")
            block_hi = meta.get("block_hi") or raw_meta.get("BLOCK_MANGAL")
            ilr_name = meta.get("ilr_circle") or raw_meta.get("ILR_ENG")
            gp_name = (gp.name_en if gp else None) or meta.get("gram_panchayat") or raw_meta.get("GP_ENG")
            patwar_name = v.patwar_circle or meta.get("patwar_circle") or raw_meta.get("PATWAR_ENG")
            sarpanch_name = (gp.sarpanch if gp else None) or (f"Sarpanch, GP {gp_name}" if gp_name else None)
            patwari_name = v.patwari or (f"Patwari, {patwar_name}" if patwar_name else None)
            tehsildar_name = (tb.tehsildar_details if tb and tb.tehsildar_details else None) or (f"Tehsildar Office, {tehsil_name}" if tehsil_name else None)
            bdo_name = f"BDO, {block_name}" if block_name else (tb.bdo_details if tb else None)

            return {
                "matched": True,
                "entity_type": "Village",
                "entity_name": v.name_en,
                "lineage": {
                    "state": "Rajasthan",
                    "division": div_name,
                    "district": dist_name,
                    "tehsil": tehsil_name,
                    "ilr_circle": ilr_name,
                    "block": block_name,
                    "block_hi": block_hi,
                    "gram_panchayat": gp_name,
                    "patwar_circle": patwar_name,
                    "village": v.name_en,
                    "village_hi": v.name_hi,
                    "village_code": v.code,
                    "lgd_code": v.lgd_code,
                    "pincode": v.pincode
                },
                "breadcrumbs": [x for x in ["Rajasthan", div_name, dist_name, tehsil_name, gp_name, v.name_en] if x],
                "details": {
                    "village_english": v.name_en,
                    "village_hindi": v.name_hi,
                    "village_code": v.code,
                    "division": div_name,
                    "district": dist_name,
                    "tehsil": tehsil_name,
                    "ilr_circle": ilr_name,
                    "block": block_name,
                    "block_hi": block_hi,
                    "gram_panchayat": gp_name,
                    "patwar_circle": patwar_name,
                    "patwari": patwari_name,
                    "sarpanch": sarpanch_name,
                    "tehsildar": tehsildar_name,
                    "bdo": bdo_name,
                    "collectorate": dist.collectorate_details if dist else None,
                    "zila_pramukh": dist.zila_pramukh if dist else None,
                    "pincode": v.pincode,
                    "lgd_code": v.lgd_code,
                    "other_matches": other_matches or []
                },
                "raw_matches": []
            }

        async def _search_village_or_gp(term_str: str) -> Optional[Dict[str, Any]]:
            st_term = f"%{term_str}%"
            t_low = term_str.lower()
            other_ctx = [tok for tok in context_tokens if tok != t_low and len(tok) >= 3]

            base_q = (
                select(Village, District.name_en.label("dist_name"), GramPanchayat.name_en.label("gp_name"))
                .outerjoin(District, Village.district_id == District.id)
                .outerjoin(GramPanchayat, Village.gram_panchayat_id == GramPanchayat.id)
                .where(
                    or_(
                        Village.name_en.ilike(st_term),
                        Village.name_hi.ilike(st_term),
                        Village.patwar_circle.ilike(st_term),
                    )
                )
            )
            v_rows = []
            # If user supplied district/tehsil context tokens (e.g. "Rampura village in Kota"), try context-filtered query first
            if other_ctx:
                ctx_filters = []
                for tok in other_ctx:
                    ct = f"%{tok}%"
                    ctx_filters.append(District.name_en.ilike(ct))
                    ctx_filters.append(GramPanchayat.name_en.ilike(ct))
                    ctx_filters.append(func.cast(Village.metadata_json, Village.name_en.type).ilike(ct))
                v_rows = (await session.execute(
                    base_q.where(or_(*ctx_filters)).order_by(func.length(Village.name_en).asc()).limit(50)
                )).all()

            if not v_rows:
                v_rows = (await session.execute(
                    base_q.order_by(func.length(Village.name_en).asc()).limit(50)
                )).all()
            if v_rows:
                scored = []
                t_low = term_str.lower()
                for v_obj, d_nm, g_nm in v_rows:
                    meta = v_obj.metadata_json if isinstance(v_obj.metadata_json, dict) else {}
                    score = 0
                    v_en_low = (v_obj.name_en or "").lower()
                    v_hi_low = (v_obj.name_hi or "").lower()
                    if v_en_low == t_low or v_hi_low == t_low:
                        score += 100
                    elif v_en_low.startswith(t_low):
                        score += 50
                    elif t_low in v_en_low:
                        score += 25
                    # Context disambiguation (e.g. "Jaroda Khurd Nagaur", "Rampura Kota")
                    haystack = " ".join(filter(None, [
                        d_nm, meta.get("district"), meta.get("tehsil"), meta.get("block"),
                        meta.get("ilr_circle"), g_nm, v_obj.patwar_circle
                    ])).lower()
                    for tok in context_tokens:
                        if tok != t_low and tok in haystack:
                            score += 40
                    scored.append((score, v_obj, d_nm or meta.get("district"), meta.get("tehsil")))

                scored.sort(key=lambda x: (-x[0], len(x[1].name_en or ""), x[1].id))
                best_v = scored[0][1]
                others = []
                for sc, vo, dn, tn in scored[1:5]:
                    if (vo.name_en or "").lower() == (best_v.name_en or "").lower() and dn:
                        lbl = f"{vo.name_en} ({tn}, {dn})" if tn else f"{vo.name_en} ({dn})"
                        if lbl not in others:
                            others.append(lbl)
                return await _build_village_result(best_v, others)

        async def _build_gp_result(gp_row: GramPanchayat, other_matches: Optional[List[str]] = None) -> Dict[str, Any]:
            dist = (await session.execute(select(District).where(District.id == gp_row.district_id))).scalar_one_or_none() if gp_row.district_id else None
            div = (await session.execute(select(Division).where(Division.id == dist.division_id))).scalar_one_or_none() if dist and dist.division_id else None
            tb = (await session.execute(select(TehsilBlock).where(TehsilBlock.id == gp_row.tehsil_block_id))).scalar_one_or_none() if gp_row.tehsil_block_id else None
            gp_meta = gp_row.metadata_json if isinstance(gp_row.metadata_json, dict) else {}
            div_name = (div.name_en if div else None) or gp_meta.get("division")
            dist_name = dist.name_en if dist else gp_meta.get("district")
            tb_name = (tb.name_en if tb else None) or gp_meta.get("block_eng")

            # Fetch constituent villages & pincodes for this Gram Panchayat
            v_rows_gp = (await session.execute(
                select(Village.name_en, Village.pincode)
                .where(Village.gram_panchayat_id == gp_row.id)
                .order_by(Village.name_en.asc())
                .limit(25)
            )).all()
            v_cnt_gp = (await session.execute(
                select(func.count(Village.id)).where(Village.gram_panchayat_id == gp_row.id)
            )).scalar() or 0
            child_villages = [r[0] for r in v_rows_gp if r[0]]
            gp_pincodes = sorted({r[1] for r in v_rows_gp if r[1]})

            return {
                "matched": True,
                "entity_type": "Gram Panchayat",
                "entity_name": gp_row.name_en,
                "lineage": {
                    "state": "Rajasthan",
                    "division": div_name,
                    "district": dist_name,
                    "tehsil_or_block": tb_name,
                    "gram_panchayat": gp_row.name_en,
                    "gram_panchayat_hi": gp_row.name_hi,
                    "sarpanch": gp_row.sarpanch,
                    "code": gp_row.code,
                    "lgd_code": gp_row.lgd_code,
                    "villages_count": v_cnt_gp,
                    "pincodes": gp_pincodes,
                },
                "breadcrumbs": [x for x in ["Rajasthan", div_name, dist_name, tb_name, gp_row.name_en] if x],
                "details": {
                    "gram_panchayat_english": gp_row.name_en,
                    "gram_panchayat_hindi": gp_row.name_hi,
                    "code": gp_row.code,
                    "sarpanch": gp_row.sarpanch,
                    "bdo": tb.bdo_details if tb else (f"BDO, {tb_name}" if tb_name else None),
                    "tehsil_or_block": tb_name,
                    "district": dist_name,
                    "division": div_name,
                    "collectorate": dist.collectorate_details if dist else None,
                    "zila_pramukh": dist.zila_pramukh if dist else None,
                    "lgd_code": gp_row.lgd_code,
                    "villages_count": v_cnt_gp,
                    "villages": child_villages,
                    "pincodes": gp_pincodes,
                    "other_matches": other_matches or [],
                },
                "raw_matches": []
            }

        async def _search_gram_panchayat(term_str: str) -> Optional[Dict[str, Any]]:
            st_term = f"%{term_str}%"
            t_low = term_str.lower()
            other_ctx = [tok for tok in context_tokens if tok != t_low and len(tok) >= 3]
            base_gp = (
                select(GramPanchayat, District.name_en.label("dist_name"), TehsilBlock.name_en.label("tb_name"))
                .outerjoin(District, GramPanchayat.district_id == District.id)
                .outerjoin(TehsilBlock, GramPanchayat.tehsil_block_id == TehsilBlock.id)
                .where(or_(GramPanchayat.name_en.ilike(st_term), GramPanchayat.name_hi.ilike(st_term)))
            )
            gp_rows = []
            if other_ctx:
                ctx_f = []
                for tok in other_ctx:
                    ct = f"%{tok}%"
                    ctx_f.append(District.name_en.ilike(ct))
                    ctx_f.append(TehsilBlock.name_en.ilike(ct))
                gp_rows = (await session.execute(
                    base_gp.where(or_(*ctx_f)).order_by(func.length(GramPanchayat.name_en).asc()).limit(30)
                )).all()
            if not gp_rows:
                gp_rows = (await session.execute(
                    base_gp.order_by(func.length(GramPanchayat.name_en).asc()).limit(30)
                )).all()
            if not gp_rows:
                return None

            scored = []
            for gp_obj, d_nm, tb_nm in gp_rows:
                sc = 0
                g_en = (gp_obj.name_en or "").lower()
                g_hi = (gp_obj.name_hi or "").lower()
                if g_en == t_low or g_hi == t_low:
                    sc += 100
                elif g_en.startswith(t_low):
                    sc += 50
                hay = " ".join(filter(None, [d_nm, tb_nm])).lower()
                for tok in other_ctx:
                    if tok in hay:
                        sc += 40
                scored.append((sc, gp_obj, d_nm, tb_nm))
            scored.sort(key=lambda x: (-x[0], len(x[1].name_en or ""), x[1].id))
            best_gp = scored[0][1]
            others = [
                f"{g.name_en} ({tb_n}, {d_n})" if tb_n else f"{g.name_en} ({d_n})"
                for _, g, d_n, tb_n in scored[1:5]
                if (g.name_en or "").lower() == (best_gp.name_en or "").lower() and d_n
            ]
            return await _build_gp_result(best_gp, others)

        async def _search_tehsil_block(term_str: str) -> Optional[Dict[str, Any]]:
            st_term = f"%{term_str}%"
            t_low = term_str.lower()
            other_ctx = [tok for tok in context_tokens if tok != t_low and len(tok) >= 3]
            base_tb = (
                select(TehsilBlock, District.name_en.label("dist_name"))
                .outerjoin(District, TehsilBlock.district_id == District.id)
                .where(or_(TehsilBlock.name_en.ilike(st_term), TehsilBlock.name_hi.ilike(st_term)))
            )
            tb_rows = []
            if other_ctx:
                ctx_f = [District.name_en.ilike(f"%{tok}%") for tok in other_ctx]
                tb_rows = (await session.execute(
                    base_tb.where(or_(*ctx_f)).order_by(func.length(TehsilBlock.name_en).asc()).limit(25)
                )).all()
            if not tb_rows:
                tb_rows = (await session.execute(
                    base_tb.order_by(func.length(TehsilBlock.name_en).asc()).limit(25)
                )).all()
            if not tb_rows:
                return None

            scored = []
            for tb_obj, d_nm in tb_rows:
                sc = 0
                tb_en = (tb_obj.name_en or "").lower()
                tb_hi = (tb_obj.name_hi or "").lower()
                etype_low = (tb_obj.entity_type or "").lower()
                if tb_en == t_low or tb_hi == t_low:
                    sc += 100
                elif tb_en.startswith(t_low):
                    sc += 50
                if is_block_intent and "block" in etype_low:
                    sc += 60
                elif is_tehsil_intent and "tehsil" in etype_low:
                    sc += 60
                if d_nm:
                    for tok in other_ctx:
                        if tok in d_nm.lower():
                            sc += 45
                scored.append((sc, tb_obj))
            scored.sort(key=lambda x: (-x[0], len(x[1].name_en or ""), x[1].id))
            tb = scored[0][1]

            dist = (await session.execute(select(District).where(District.id == tb.district_id))).scalar_one_or_none() if tb.district_id else None
            div = (await session.execute(select(Division).where(Division.id == dist.division_id))).scalar_one_or_none() if dist and dist.division_id else None
            sd = (await session.execute(select(SubDivision).where(SubDivision.id == tb.sub_division_id))).scalar_one_or_none() if tb.sub_division_id else None

            gp_cnt = (await session.execute(select(func.count(GramPanchayat.id)).where(GramPanchayat.tehsil_block_id == tb.id))).scalar() or 0
            block_gp_ids_subq = select(GramPanchayat.id).where(GramPanchayat.tehsil_block_id == tb.id)
            v_cnt = (await session.execute(
                select(func.count(Village.id)).where(
                    or_(Village.tehsil_block_id == tb.id, Village.gram_panchayat_id.in_(block_gp_ids_subq))
                )
            )).scalar() or 0
            sample_gps = [r[0] for r in (await session.execute(
                select(GramPanchayat.name_en).where(GramPanchayat.tehsil_block_id == tb.id).order_by(GramPanchayat.name_en.asc()).limit(12)
            )).all() if r[0]]

            return {
                "matched": True,
                "entity_type": tb.entity_type,
                "entity_name": tb.name_en,
                "lineage": {
                    "state": "Rajasthan",
                    "division": div.name_en if div else None,
                    "district": dist.name_en if dist else None,
                    "sub_division": sd.name_en if sd else None,
                    "tehsil_or_block": tb.name_en,
                    "tehsil_or_block_hi": tb.name_hi,
                    "entity_type": tb.entity_type,
                    "code": tb.code,
                    "lgd_code": tb.lgd_code,
                    "gram_panchayats_count": gp_cnt,
                    "villages_count": v_cnt,
                },
                "breadcrumbs": [x for x in ["Rajasthan", div.name_en if div else None, dist.name_en if dist else None, sd.name_en if sd else None, tb.name_en] if x],
                "details": {
                    "entity_english": tb.name_en,
                    "entity_hindi": tb.name_hi,
                    "entity_type": tb.entity_type,
                    "code": tb.code,
                    "tehsildar": tb.tehsildar_details,
                    "bdo": tb.bdo_details,
                    "sdm_jurisdiction": sd.sdm_jurisdiction if sd else None,
                    "collectorate": dist.collectorate_details if dist else None,
                    "zila_pramukh": dist.zila_pramukh if dist else None,
                    "lgd_code": tb.lgd_code,
                    "gram_panchayats_count": gp_cnt,
                    "gram_panchayats": sample_gps,
                    "villages_count": v_cnt,
                },
                "raw_matches": []
            }

            # Check Gram Panchayats (fallback inside _search_village_or_gp)
            return await _search_gram_panchayat(term_str)

        async def _search_pincode_by_place(term_str: str):
            st_term = f"%{term_str}%"
            # Check raj_masters.pincode_localities first for exact/close locality or post office match
            try:
                rm_loc = (await session.execute(
                    text("""
                        SELECT pincode, locality_name, office_name
                        FROM raj_masters.pincode_localities
                        WHERE locality_name ILIKE :t OR office_name ILIKE :t OR subdist_name ILIKE :t
                        ORDER BY
                            CASE WHEN LOWER(locality_name) = LOWER(:exact) THEN 0
                                 WHEN LOWER(office_name) = LOWER(:exact) THEN 1
                                 WHEN locality_name ILIKE :prefix THEN 2
                                 ELSE 3 END,
                            pincode ASC
                        LIMIT 1
                    """),
                    {"t": st_term, "exact": term_str, "prefix": f"{term_str}%"}
                )).mappings().first()
                if rm_loc:
                    p_obj = (await session.execute(select(Pincode).where(Pincode.pincode == rm_loc["pincode"]))).scalar_one_or_none()
                    if p_obj:
                        return await _build_pincode_result(session, p_obj, matched_locality=rm_loc["locality_name"] or rm_loc["office_name"])
            except Exception:
                pass

            # Check public.pincodes directly
            p_obj = (await session.execute(
                select(Pincode).where(
                    or_(
                        Pincode.city_or_village.ilike(st_term),
                        func.cast(Pincode.metadata_json, Pincode.city_or_village.type).ilike(st_term)
                    )
                ).order_by(Pincode.pincode.asc()).limit(1)
            )).scalar_one_or_none()
            if p_obj:
                return await _build_pincode_result(session, p_obj)
            return None

        expanded_terms = []
        for t in terms_to_try:
            if t not in expanded_terms:
                expanded_terms.append(t)
            nfkd_t = unicodedata.normalize("NFKD", t)
            if nfkd_t not in expanded_terms:
                expanded_terms.append(nfkd_t)
            no_nukta_t = nfkd_t.replace("\u093c", "")
            if no_nukta_t not in expanded_terms:
                expanded_terms.append(no_nukta_t)
        terms_to_try = expanded_terms

        if is_pincode_intent and not (is_gp_intent or is_block_intent or is_tehsil_intent):
            for term in terms_to_try:
                p_res = await _search_pincode_by_place(term)
                if p_res:
                    return p_res

        if is_gp_intent:
            for term in terms_to_try:
                if term.lower() in context_tokens and len(context_tokens) > 1:
                    is_known_dist = (await session.execute(select(District.id).where(
                        or_(District.name_en.ilike(term), District.name_hi.ilike(term))
                    ).limit(1))).scalar_one_or_none()
                    if is_known_dist:
                        continue
                gp_res = await _search_gram_panchayat(term)
                if gp_res:
                    return gp_res

        if is_block_intent or is_tehsil_intent:
            for term in terms_to_try:
                if term.lower() in context_tokens and len(context_tokens) > 1:
                    is_known_dist = (await session.execute(select(District.id).where(
                        or_(District.name_en.ilike(term), District.name_hi.ilike(term))
                    ).limit(1))).scalar_one_or_none()
                    if is_known_dist:
                        continue
                tb_res = await _search_tehsil_block(term)
                if tb_res:
                    return tb_res

        if is_village_intent:
            for term in terms_to_try:
                # Skip pure district/division context tokens if a longer/village term exists
                if term.lower() in context_tokens and len(context_tokens) > 1:
                    is_known_dist = (await session.execute(select(District.id).where(
                        or_(District.name_en.ilike(term), District.name_hi.ilike(term))
                    ).limit(1))).scalar_one_or_none()
                    if is_known_dist:
                        continue
                v_res = await _search_village_or_gp(term)
                if v_res:
                    return v_res

        if has_explicit_named_division and not (is_pincode_intent or is_gp_intent or is_block_intent or is_tehsil_intent or is_village_intent):
            for term in terms_to_try:
                sterm = f"%{term}%"
                div = (await session.execute(select(Division).where(
                    or_(Division.name_en.ilike(sterm), Division.name_hi.ilike(sterm))
                ).limit(1))).scalar_one_or_none()
                if div:
                    dist_list = (await session.execute(select(District).where(District.division_id == div.id))).scalars().all()
                    result["matched"] = True
                    result["entity_type"] = "Division"
                    result["entity_name"] = div.name_en
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div.name_en,
                        "divisional_commissioner": div.divisional_commissioner,
                        "districts": [d.name_en for d in dist_list]
                    }
                    result["breadcrumbs"] = ["Rajasthan", div.name_en]
                    result["details"] = {
                        "division_english": div.name_en,
                        "division_hindi": div.name_hi,
                        "divisional_commissioner": div.divisional_commissioner,
                        "districts_count": len(dist_list),
                        "districts": [d.name_en for d in dist_list],
                        "lgd_code": div.lgd_code,
                        "direct_count_query": is_single_count_intent,
                        "count_target": "districts" if is_single_count_intent else None,
                        "count_value": len(dist_list) if is_single_count_intent else None,
                        "count_scope": div.name_en,
                    }
                    return result

        for term in terms_to_try:
            sterm = f"%{term}%"

            # Check Districts
            dst = (await session.execute(select(District).where(
                or_(District.name_en.ilike(sterm), District.name_hi.ilike(sterm))
            ).limit(1))).scalar_one_or_none()
            if dst:
                div = (await session.execute(select(Division).where(Division.id == dst.division_id))).scalar_one_or_none() if dst.division_id else None
                v_cnt = (await session.execute(select(func.count(Village.id)).where(Village.district_id == dst.id))).scalar() or 0
                tb_cnt = (await session.execute(select(func.count(TehsilBlock.id)).where(TehsilBlock.district_id == dst.id))).scalar() or 0
                gp_cnt = (await session.execute(select(func.count(GramPanchayat.id)).where(GramPanchayat.district_id == dst.id))).scalar() or 0
                ulb_cnt = (await session.execute(select(func.count(UrbanLocalBody.id)).where(UrbanLocalBody.district_id == dst.id))).scalar() or 0

                q_lower = clean_query.lower()
                is_count_query = is_direct_count
                asked_villages = any(k in q_lower for k in ["village", "villages", "gaon", "गांव", "गाँव"])
                asked_tehsils = any(k in q_lower for k in ["tehsil", "tehsils", "block", "blocks", "तहसील", "ब्लॉक"])
                asked_panchayats = any(k in q_lower for k in ["panchayat", "gram panchayat", "पंचायत"])
                asked_ulbs = any(k in q_lower for k in ["ulb", "urban local", "municipal", "नगर निगम", "नगरीय निकाय"])

                direct_count_tgt = None
                direct_count_val = None
                if is_single_count_intent:
                    if asked_villages:
                        direct_count_tgt, direct_count_val = "villages", v_cnt
                    elif asked_tehsils:
                        direct_count_tgt, direct_count_val = "tehsils", tb_cnt
                    elif asked_panchayats:
                        direct_count_tgt, direct_count_val = "gram_panchayats", gp_cnt
                    elif asked_ulbs:
                        direct_count_tgt, direct_count_val = "ulbs", ulb_cnt

                result["matched"] = True
                result["entity_type"] = "District"
                result["entity_name"] = dst.name_en
                result["lineage"] = {
                    "state": "Rajasthan",
                    "division": div.name_en if div else None,
                    "district": dst.name_en,
                    "collectorate": dst.collectorate_details,
                    "zila_parishad": dst.zila_parishad_details,
                    "zila_pramukh": dst.zila_pramukh,
                    "lgd_code": dst.lgd_code,
                    "villages_count": v_cnt,
                    "tehsils_count": tb_cnt
                }
                result["breadcrumbs"] = [x for x in ["Rajasthan", div.name_en if div else None, dst.name_en] if x]
                result["details"] = {
                    "district_english": dst.name_en,
                    "district_hindi": dst.name_hi,
                    "division": div.name_en if div else None,
                    "zila_pramukh": dst.zila_pramukh,
                    "collectorate": dst.collectorate_details,
                    "lgd_code": dst.lgd_code,
                    "is_count_query": is_count_query,
                    "direct_count_query": bool(direct_count_tgt is not None),
                    "count_target": direct_count_tgt,
                    "count_value": direct_count_val,
                    "count_scope": f"{dst.name_en} District",
                    "villages_count": v_cnt,
                    "tehsils_count": tb_cnt,
                    "gram_panchayats_count": gp_cnt,
                    "ulbs_count": ulb_cnt,
                    "asked_villages": asked_villages,
                    "asked_tehsils": asked_tehsils,
                    "asked_panchayats": asked_panchayats
                }
                return result

            # Check Tehsils & Blocks
            tb_res = await _search_tehsil_block(term)
            if tb_res:
                return tb_res

            # Check Urban Local Bodies
            ulb = (await session.execute(select(UrbanLocalBody).where(
                or_(UrbanLocalBody.name_en.ilike(sterm), UrbanLocalBody.name_hi.ilike(sterm), UrbanLocalBody.city_name.ilike(sterm))
            ).limit(1))).scalar_one_or_none()
            if ulb:
                dist = (await session.execute(select(District).where(District.id == ulb.district_id))).scalar_one_or_none()
                div = (await session.execute(select(Division).where(Division.id == dist.division_id))).scalar_one_or_none() if dist and dist.division_id else None
                result["matched"] = True
                result["entity_type"] = f"Urban Local Body ({ulb.ulb_type})"
                result["entity_name"] = ulb.name_en
                result["lineage"] = {
                    "state": "Rajasthan",
                    "division": div.name_en if div else None,
                    "district": dist.name_en if dist else None,
                    "city": ulb.city_name,
                    "ulb_name": ulb.name_en,
                    "ulb_type": ulb.ulb_type,
                    "lgd_code": ulb.lgd_code,
                    "pincode": ulb.pincode
                }
                result["breadcrumbs"] = [x for x in ["Rajasthan", div.name_en if div else None, dist.name_en if dist else None, ulb.name_en] if x]
                result["details"] = {
                    "ulb_english": ulb.name_en,
                    "ulb_hindi": ulb.name_hi,
                    "ulb_type": ulb.ulb_type,
                    "city": ulb.city_name,
                    "district": dist.name_en if dist else None,
                    "collectorate": dist.collectorate_details if dist else None,
                    "pincode": ulb.pincode,
                    "lgd_code": ulb.lgd_code
                }
                return result

            # Check Villages & Gram Panchayats
            v_res = await _search_village_or_gp(term)
            if v_res:
                return v_res

            # Check Divisions
            div = (await session.execute(select(Division).where(
                or_(Division.name_en.ilike(sterm), Division.name_hi.ilike(sterm))
            ).limit(1))).scalar_one_or_none()
            if div:
                dist_list = (await session.execute(select(District).where(District.division_id == div.id))).scalars().all()
                result["matched"] = True
                result["entity_type"] = "Division"
                result["entity_name"] = div.name_en
                result["lineage"] = {
                    "state": "Rajasthan",
                    "division": div.name_en,
                    "divisional_commissioner": div.divisional_commissioner,
                    "districts": [d.name_en for d in dist_list]
                }
                result["breadcrumbs"] = ["Rajasthan", div.name_en]
                result["details"] = {
                    "division_english": div.name_en,
                    "division_hindi": div.name_hi,
                    "divisional_commissioner": div.divisional_commissioner,
                    "districts_count": len(dist_list),
                    "districts": [d.name_en for d in dist_list],
                    "lgd_code": div.lgd_code,
                    "direct_count_query": is_single_count_intent,
                    "count_target": "districts" if is_single_count_intent else None,
                    "count_value": len(dist_list) if is_single_count_intent else None,
                    "count_scope": div.name_en,
                }
                return result

            # If this is a multi-word phrase (e.g. "Saran Nagar", "Lambia Kalan", "Malviya Nagar"),
            # check pincode localities/offices before breaking down to single-word partial matches
            if len(term.split()) >= 2:
                p_res = await _search_pincode_by_place(term)
                if p_res:
                    return p_res

        # 4. Fallback: search Pincode localities/offices for any unmatched place name (e.g., "Saran Nagar", "Bhiwari")
        if not is_pincode_intent:
            for term in terms_to_try:
                p_res = await _search_pincode_by_place(term)
                if p_res:
                    return p_res

    return result

def _lookup_in_memory_master(query: str) -> Dict[str, Any]:
    from app.db.init_db import (
        FALLBACK_DIVISIONS, FALLBACK_DISTRICTS, FALLBACK_SUBDIVISIONS,
        FALLBACK_TEHSILS_BLOCKS, FALLBACK_GRAM_PANCHAYATS, FALLBACK_VILLAGES,
        FALLBACK_ULBS, FALLBACK_PINCODES
    )
    clean_query = query.strip()
    digits = re.findall(r"\b\d{6}\b", clean_query)

    result: Dict[str, Any] = {
        "matched": False,
        "entity_type": None,
        "entity_name": None,
        "lineage": {},
        "breadcrumbs": [],
        "details": {},
        "raw_matches": []
    }

    RAJASTHAN_PIN_PREFIX_MAP = {
        "301": {"district": "Alwar / Khairthal-Tijara / Kotputli", "division": "Jaipur Division"},
        "302": {"district": "Jaipur", "division": "Jaipur Division"},
        "303": {"district": "Jaipur Rural / Dausa / Dudu", "division": "Jaipur Division"},
        "304": {"district": "Tonk", "division": "Ajmer Division"},
        "305": {"district": "Ajmer / Beawar / Kekri", "division": "Ajmer Division"},
        "306": {"district": "Pali", "division": "Pali Division"},
        "307": {"district": "Sirohi", "division": "Pali Division"},
        "311": {"district": "Bhilwara / Shahpura", "division": "Udaipur Division"},
        "312": {"district": "Chittorgarh / Pratapgarh", "division": "Udaipur Division"},
        "313": {"district": "Udaipur / Rajsamand / Salumbar", "division": "Udaipur Division"},
        "314": {"district": "Dungarpur", "division": "Banswara Division"},
        "321": {"district": "Bharatpur / Deeg", "division": "Bharatpur Division"},
        "322": {"district": "Sawai Madhopur / Gangapur City / Karauli", "division": "Bharatpur Division"},
        "323": {"district": "Bundi", "division": "Kota Division"},
        "324": {"district": "Kota", "division": "Kota Division"},
        "325": {"district": "Baran / Kota Rural", "division": "Kota Division"},
        "326": {"district": "Jhalawar", "division": "Kota Division"},
        "327": {"district": "Banswara", "division": "Banswara Division"},
        "328": {"district": "Dholpur", "division": "Bharatpur Division"},
        "331": {"district": "Churu", "division": "Sikar Division"},
        "332": {"district": "Sikar / Neem Ka Thana", "division": "Sikar Division"},
        "333": {"district": "Jhunjhunu", "division": "Sikar Division"},
        "334": {"district": "Bikaner", "division": "Bikaner Division"},
        "335": {"district": "Sri Ganganagar / Anupgarh / Hanumangarh", "division": "Bikaner Division"},
        "341": {"district": "Nagaur / Didwana-Kuchaman", "division": "Ajmer Division"},
        "342": {"district": "Jodhpur / Jodhpur Rural / Phalodi", "division": "Jodhpur Division"},
        "343": {"district": "Jalore / Sanchore", "division": "Pali Division"},
        "344": {"district": "Barmer / Balotra", "division": "Jodhpur Division"},
        "345": {"district": "Jaisalmer", "division": "Jodhpur Division"}
    }

    # 1. Pincode Search
    if digits:
        pin = digits[0]
        # A. Check FALLBACK_PINCODES
        for p in FALLBACK_PINCODES:
            if p["pincode"] == pin:
                dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == p.get("district_id")), None)
                div = next((dv for dv in FALLBACK_DIVISIONS if dv["rajmaster_id"] == p.get("division_id")), None)
                tb = next((t for t in FALLBACK_TEHSILS_BLOCKS if t["rajmaster_id"] == p.get("tehsil_block_id")), None)
                ulb = next((u for u in FALLBACK_ULBS if u["rajmaster_id"] == p.get("ulb_id")), None)
                gp = next((g for g in FALLBACK_GRAM_PANCHAYATS if g["rajmaster_id"] == p.get("gram_panchayat_id")), None)
                result["matched"] = True
                result["entity_type"] = "Pincode"
                result["entity_name"] = f"Pincode {pin} ({p['city_or_village']})"
                result["lineage"] = {
                    "state": "Rajasthan",
                    "division": div["name_en"] if div else None,
                    "district": dist["name_en"] if dist else None,
                    "tehsil_or_block": tb["name_en"] if tb else None,
                    "ulb": ulb["name_en"] if ulb else None,
                    "gram_panchayat": gp["name_en"] if gp else None,
                    "area_or_village": p["city_or_village"],
                    "pincode": pin
                }
                result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, tb["name_en"] if tb else None, p["city_or_village"]] if x]
                result["details"] = {
                    "pincode": pin,
                    "city_or_village": p["city_or_village"],
                    "district": dist["name_en"] if dist else None,
                    "division": div["name_en"] if div else None,
                    "tehsil": tb["name_en"] if tb else None,
                    "ulb": ulb["name_en"] if ulb else None,
                    "gram_panchayat": gp["name_en"] if gp else None,
                    "zila_pramukh": dist.get("zila_pramukh") if dist else None,
                    "collectorate": f"District Collectorate, {dist['name_en']}" if dist else None
                }
                return result

        # B. Check FALLBACK_VILLAGES
        for v in FALLBACK_VILLAGES:
            if v.get("pincode") == pin:
                dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == v.get("district_id")), None)
                div = next((dv for dv in FALLBACK_DIVISIONS if dist and dv["rajmaster_id"] == dist.get("division_id")), None)
                tb = next((t for t in FALLBACK_TEHSILS_BLOCKS if t["rajmaster_id"] == v.get("tehsil_block_id")), None)
                gp = next((g for g in FALLBACK_GRAM_PANCHAYATS if g["rajmaster_id"] == v.get("gram_panchayat_id")), None)
                result["matched"] = True
                result["entity_type"] = "Pincode"
                result["entity_name"] = f"Pincode {pin} ({v['name_en']})"
                result["lineage"] = {
                    "state": "Rajasthan",
                    "division": div["name_en"] if div else None,
                    "district": dist["name_en"] if dist else None,
                    "tehsil_or_block": tb["name_en"] if tb else None,
                    "gram_panchayat": gp["name_en"] if gp else None,
                    "area_or_village": v["name_en"],
                    "patwar_circle": v.get("patwar_circle"),
                    "patwari": v.get("patwari"),
                    "pincode": pin
                }
                result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, v["name_en"]] if x]
                result["details"] = {
                    "pincode": pin,
                    "city_or_village": v["name_en"],
                    "district": dist["name_en"] if dist else None,
                    "division": div["name_en"] if div else None,
                    "tehsil": tb["name_en"] if tb else None,
                    "gram_panchayat": gp["name_en"] if gp else None
                }
                return result

        # C. Fallback Prefix Range Mapping (any 30xxxx - 34xxxx code)
        pref = pin[:3]
        if pref in RAJASTHAN_PIN_PREFIX_MAP:
            info = RAJASTHAN_PIN_PREFIX_MAP[pref]
            result["matched"] = True
            result["entity_type"] = "Pincode"
            result["entity_name"] = f"Pincode {pin}"
            result["lineage"] = {
                "state": "Rajasthan",
                "division": info["division"],
                "district": info["district"],
                "area_or_village": f"Pincode {pin} Postal Delivery Zone",
                "pincode": pin
            }
            result["breadcrumbs"] = ["Rajasthan", info["division"], info["district"], f"Pincode {pin}"]
            result["details"] = {
                "pincode": pin,
                "city_or_village": f"Postal Delivery Zone {pin}",
                "district": info["district"],
                "division": info["division"],
                "state": "Rajasthan",
                "postal_circle": "Rajasthan Postal Circle (Zone 3)"
            }
            return result

    q_lower = clean_query.lower()
    raw_words = [w for w in re.split(r"[ ,?.!]+", clean_query) if len(w) >= 2]
    candidates = [w for w in raw_words if w.lower() not in STOP_WORDS and len(w) >= 3]

    terms = []
    if len(candidates) >= 2:
        terms.append(" ".join(candidates[:2]).lower())
    terms.extend([c.lower() for c in candidates])
    for c in list(candidates):
        c_low = c.lower()
        if c_low in NAME_ALIASES:
            terms.extend([a.lower() for a in NAME_ALIASES[c_low]])
    if not terms:
        terms = [q_lower]

    check_divisions_first = any(k in q_lower for k in ["division", "sambhag", "संभाग"]) and not any(
        any(alias in q_lower for alias in NAME_ALIASES.get(c.lower(), [c.lower()]))
        for c in candidates if any(d["name_en"].lower() == c.lower() for d in FALLBACK_DISTRICTS)
    )

    def match_village():
        for term in terms:
            for v in FALLBACK_VILLAGES:
                v_en = v["name_en"].lower()
                v_hi = v["name_hi"]
                if term == v_en or term == v_hi or term in v_en or (len(term) >= 4 and v_en in term):
                    dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == v.get("district_id")), None)
                    div = next((dv for dv in FALLBACK_DIVISIONS if dist and dv["rajmaster_id"] == dist.get("division_id")), None)
                    tb = next((t for t in FALLBACK_TEHSILS_BLOCKS if t["rajmaster_id"] == v.get("tehsil_block_id")), None)
                    gp = next((g for g in FALLBACK_GRAM_PANCHAYATS if g["rajmaster_id"] == v.get("gram_panchayat_id")), None)
                    result["matched"] = True
                    result["entity_type"] = "Village"
                    result["entity_name"] = v["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div["name_en"] if div else None,
                        "district": dist["name_en"] if dist else None,
                        "tehsil": tb["name_en"] if tb else None,
                        "gram_panchayat": gp["name_en"] if gp else None,
                        "patwar_circle": v.get("patwar_circle"),
                        "patwari": v.get("patwari"),
                        "village": v["name_en"],
                        "lgd_code": v.get("lgd_code"),
                        "pincode": v.get("pincode")
                    }
                    result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, tb["name_en"] if tb else None, gp["name_en"] if gp else None, v["name_en"]] if x]
                    result["details"] = {
                        "village_english": v["name_en"],
                        "village_hindi": v["name_hi"],
                        "patwar_circle": v.get("patwar_circle"),
                        "patwari": v.get("patwari"),
                        "sarpanch": gp.get("sarpanch") if gp else None,
                        "pincode": v.get("pincode"),
                        "lgd_code": v.get("lgd_code")
                    }
                    return result
        return None

    def match_gram_panchayat():
        for term in terms:
            for gp in FALLBACK_GRAM_PANCHAYATS:
                gp_en = gp["name_en"].lower()
                gp_hi = gp["name_hi"]
                if term == gp_en or term == gp_hi or term in gp_en or (len(term) >= 4 and gp_en in term):
                    dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == gp.get("district_id")), None)
                    div = next((dv for dv in FALLBACK_DIVISIONS if dist and dv["rajmaster_id"] == dist.get("division_id")), None)
                    tb = next((t for t in FALLBACK_TEHSILS_BLOCKS if t["rajmaster_id"] == gp.get("tehsil_block_id")), None)
                    result["matched"] = True
                    result["entity_type"] = "Gram Panchayat"
                    result["entity_name"] = gp["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div["name_en"] if div else None,
                        "district": dist["name_en"] if dist else None,
                        "tehsil_or_block": tb["name_en"] if tb else None,
                        "gram_panchayat": gp["name_en"],
                        "sarpanch": gp.get("sarpanch"),
                        "lgd_code": gp.get("lgd_code")
                    }
                    result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, tb["name_en"] if tb else None, gp["name_en"]] if x]
                    result["details"] = {
                        "gram_panchayat_english": gp["name_en"],
                        "gram_panchayat_hindi": gp["name_hi"],
                        "sarpanch": gp.get("sarpanch"),
                        "tehsil_or_block": tb["name_en"] if tb else None,
                        "district": dist["name_en"] if dist else None,
                        "division": div["name_en"] if div else None,
                        "lgd_code": gp.get("lgd_code")
                    }
                    return result
        return None

    def match_tehsil_block():
        for term in terms:
            for tb in FALLBACK_TEHSILS_BLOCKS:
                tb_en = tb["name_en"].lower()
                tb_hi = tb["name_hi"]
                if term == tb_en or term == tb_hi or term in tb_en or (len(term) >= 4 and tb_en in term):
                    dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == tb.get("district_id")), None)
                    div = next((dv for dv in FALLBACK_DIVISIONS if dist and dv["rajmaster_id"] == dist.get("division_id")), None)
                    result["matched"] = True
                    result["entity_type"] = tb.get("entity_type") or "Tehsil"
                    result["entity_name"] = tb["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div["name_en"] if div else None,
                        "district": dist["name_en"] if dist else None,
                        "tehsil_or_block": tb["name_en"],
                        "tehsildar": tb.get("tehsildar_details"),
                        "bdo": tb.get("bdo_details"),
                        "lgd_code": tb.get("lgd_code")
                    }
                    result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, tb["name_en"]] if x]
                    result["details"] = {
                        "tehsil_block_english": tb["name_en"],
                        "tehsil_block_hindi": tb["name_hi"],
                        "entity_type": tb.get("entity_type"),
                        "district": dist["name_en"] if dist else None,
                        "division": div["name_en"] if div else None,
                        "tehsildar": tb.get("tehsildar_details"),
                        "bdo": tb.get("bdo_details"),
                        "lgd_code": tb.get("lgd_code")
                    }
                    return result
        return None

    def match_ulb():
        for term in terms:
            for u in FALLBACK_ULBS:
                u_en = u["name_en"].lower()
                u_hi = u["name_hi"]
                u_city = (u.get("city_name") or "").lower()
                if term == u_en or term in u_en or term == u_hi or (u_city and term == u_city):
                    dist = next((d for d in FALLBACK_DISTRICTS if d["rajmaster_id"] == u.get("district_id")), None)
                    div = next((dv for dv in FALLBACK_DIVISIONS if dist and dv["rajmaster_id"] == dist.get("division_id")), None)
                    result["matched"] = True
                    result["entity_type"] = "UrbanLocalBody"
                    result["entity_name"] = u["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div["name_en"] if div else None,
                        "district": dist["name_en"] if dist else None,
                        "ulb_name": u["name_en"],
                        "ulb_type": u.get("ulb_type"),
                        "city": u.get("city_name"),
                        "pincode": u.get("pincode"),
                        "lgd_code": u.get("lgd_code")
                    }
                    result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, dist["name_en"] if dist else None, u["name_en"]] if x]
                    result["details"] = {
                        "ulb_english": u["name_en"],
                        "ulb_hindi": u["name_hi"],
                        "ulb_type": u.get("ulb_type"),
                        "city": u.get("city_name"),
                        "district": dist["name_en"] if dist else None,
                        "pincode": u.get("pincode"),
                        "lgd_code": u.get("lgd_code")
                    }
                    return result
        return None

    def match_district():
        for term in terms:
            for d in FALLBACK_DISTRICTS:
                d_en = d["name_en"].lower()
                d_hi = d["name_hi"]
                if term == d_en or term in d_en or term == d_hi or term in d_hi:
                    div = next((dv for dv in FALLBACK_DIVISIONS if dv["rajmaster_id"] == d.get("division_id")), None)
                    result["matched"] = True
                    result["entity_type"] = "District"
                    result["entity_name"] = d["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": div["name_en"] if div else "Jodhpur Division",
                        "district": d["name_en"],
                        "collectorate": f"District Collectorate, {d['name_en']}",
                        "zila_parishad": f"Zila Parishad {d['name_en']}",
                        "zila_pramukh": d.get("zila_pramukh") or f"Zila Pramukh, {d['name_en']}",
                        "lgd_code": d.get("lgd_code") or 773
                    }
                    result["breadcrumbs"] = [x for x in ["Rajasthan", div["name_en"] if div else None, d["name_en"]] if x]
                    result["details"] = {
                        "district_english": d["name_en"],
                        "district_hindi": d["name_hi"],
                        "division": div["name_en"] if div else None,
                        "zila_pramukh": d.get("zila_pramukh"),
                        "collectorate": f"District Collectorate, {d['name_en']}",
                        "lgd_code": d.get("lgd_code")
                    }
                    return result
        return None

    is_direct_count_fb = bool(
        re.search(r"\b(?:count|number\s+of|how\s+many|total\s+(?:number|count)?|kitne|kitni|sankhya)\b", q_lower)
        or any(w in q_lower for w in ["संख्या", "कितने", "कितनी"])
    )
    explicit_list_fb = bool(
        re.search(r"\b(?:list|name|names|naam|which|kaun|kaun\s*se|kaunsi|show\s+all)\b", q_lower)
        or any(w in q_lower for w in ["नाम", "सूची", "बताएं", "दिखाएं", "कौन"])
    )
    is_single_count_fb = is_direct_count_fb and not explicit_list_fb
    has_explicit_div_fb = bool(
        re.search(r"\b[a-z]+\s+(?:division|sambhag)\b", q_lower)
        or re.search(r"[\u0900-\u097F]+\s+संभाग", q_lower)
    )
    has_div_word_fb = any(w in q_lower for w in ["division", "divisions", "sambhag", "संभाग"])
    has_dist_word_fb = any(w in q_lower for w in ["district", "districts", "जिला", "जिले", "zila", "zile"])

    def match_division():
        for term in terms:
            for dv in FALLBACK_DIVISIONS:
                dv_en = dv["name_en"].lower()
                dv_hi = dv["name_hi"]
                clean_dv_en = dv_en.replace(" division", "")
                if term in dv_en or term == clean_dv_en or term in dv_hi:
                    child_districts = [cd["name_en"] for cd in FALLBACK_DISTRICTS if cd.get("division_id") == dv["rajmaster_id"]]
                    result["matched"] = True
                    result["entity_type"] = "Division"
                    result["entity_name"] = dv["name_en"]
                    result["lineage"] = {
                        "state": "Rajasthan",
                        "division": dv["name_en"],
                        "divisional_commissioner": dv.get("divisional_commissioner"),
                        "districts": child_districts
                    }
                    result["breadcrumbs"] = ["Rajasthan", dv["name_en"]]
                    result["details"] = {
                        "division_english": dv["name_en"],
                        "division_hindi": dv["name_hi"],
                        "divisional_commissioner": dv.get("divisional_commissioner"),
                        "districts_count": len(child_districts),
                        "districts": child_districts,
                        "lgd_code": dv.get("lgd_code"),
                        "direct_count_query": is_single_count_fb,
                        "count_target": "districts" if is_single_count_fb else None,
                        "count_value": len(child_districts) if is_single_count_fb else None,
                        "count_scope": dv["name_en"],
                    }
                    return result
        return None

    # Check match priority
    if is_single_count_fb and not has_explicit_div_fb:
        if has_div_word_fb and not has_dist_word_fb:
            result["matched"] = True
            result["entity_type"] = "State"
            result["entity_name"] = "Rajasthan"
            result["lineage"] = {"state": "Rajasthan", "divisions_count": len(FALLBACK_DIVISIONS)}
            result["breadcrumbs"] = ["Rajasthan", f"{len(FALLBACK_DIVISIONS)} Divisions"]
            result["details"] = {
                "direct_count_query": True,
                "count_target": "divisions",
                "count_value": len(FALLBACK_DIVISIONS),
                "count_scope": "Rajasthan",
            }
            return result
        if has_dist_word_fb and ("rajasthan" in q_lower or "राजस्थान" in q_lower):
            result["matched"] = True
            result["entity_type"] = "State"
            result["entity_name"] = "Rajasthan"
            result["lineage"] = {"state": "Rajasthan", "districts_count": len(FALLBACK_DISTRICTS)}
            result["breadcrumbs"] = ["Rajasthan", f"{len(FALLBACK_DISTRICTS)} Districts"]
            result["details"] = {
                "direct_count_query": True,
                "count_target": "districts",
                "count_value": len(FALLBACK_DISTRICTS),
                "count_scope": "Rajasthan",
            }
            return result

    if has_explicit_div_fb and not any(k in q_lower for k in ["village", "gaon", "गाँव", "ग्राम", "panchayat", "tehsil", "block", "तहसील", "ब्लॉक"]):
        m = match_division()
        if m: return m

    if any(k in q_lower for k in ["village", "gaon", "गाँव", "ग्राम"]):
        m = match_village()
        if m: return m

    if any(k in q_lower for k in ["panchayat", "sarpanch", "सरपंच", "पंचायत"]):
        m = match_gram_panchayat()
        if m: return m

    if any(k in q_lower for k in ["tehsil", "block", "तहसील", "ब्लॉक", "samiti", "समिति"]):
        m = match_tehsil_block()
        if m: return m

    if any(k in q_lower for k in ["corporation", "municipality", "nigam", "parishad", "निगम", "परिषद", "पालिका"]):
        m = match_ulb()
        if m: return m

    if check_divisions_first:
        m = match_division()
        if m: return m
        m = match_district()
        if m: return m
    else:
        m = match_village()
        if m: return m
        m = match_gram_panchayat()
        if m: return m
        m = match_tehsil_block()
        if m: return m
        m = match_ulb()
        if m: return m
        m = match_district()
        if m: return m
        m = match_division()
        if m: return m

    # 4. Check State (Rajasthan or count queries)
    if any(k in q_lower for k in ["rajasthan", "division", "district", "sambhag", "संभाग"]):
        result["matched"] = True
        result["entity_type"] = "State"
        result["entity_name"] = "Rajasthan"
        result["lineage"] = {
            "state": "Rajasthan",
            "divisions_count": len(FALLBACK_DIVISIONS),
            "districts_count": len(FALLBACK_DISTRICTS)
        }
        result["breadcrumbs"] = ["Rajasthan", "10 Administrative Divisions"]
        result["details"] = {
            "state_english": "Rajasthan",
            "state_hindi": "राजस्थान",
            "chief_secretary": "Chief Secretary, Government of Rajasthan",
            "governance_details": "Government Secretariat, Jaipur",
            "divisions": [d["name_en"] for d in FALLBACK_DIVISIONS],
            "districts_count": len(FALLBACK_DISTRICTS),
            "lgd_code": 8
        }
        return result

    return result

async def lookup_geographic_hierarchy(query: str) -> Dict[str, Any]:
    """
    High-precision fuzzy & exact search across all 6 Rajasthan geographic and administrative levels,
    reconstructing full top-down and bottom-up lineage.
    """
    try:
        res = await _lookup_geographic_hierarchy_impl(query)
        if res.get("matched"):
            return res
    except Exception as e:
        logger.warning(f"DB search error in lookup_geographic_hierarchy: {e}")

    # Fallback to in-memory authoritative Rajasthan Master Directory
    return _lookup_in_memory_master(query)
