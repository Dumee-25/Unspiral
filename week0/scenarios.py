"""Ten realistic social scenarios for Week-0 prompt validation (§7)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

from app.models import ScenarioIn  # noqa: E402

SCENARIOS: list[ScenarioIn] = [
    ScenarioIn(
        scenario="I said something dumb at the club meeting and now I think everyone hates me",
        actors=["me", "the committee", "Ravindu"],
        feared_outcome="they quietly push me out of the association",
        hoped_outcome="nobody actually cares and it blows over",
        already_done="nothing yet, meeting was 3 hours ago",
    ),
    ScenarioIn(
        scenario="I apologized to Sena over text for snapping at her and she just replied 'ok.'",
        actors=["me", "Sena"],
        feared_outcome="she's done with me and our friendship slowly dies",
        hoped_outcome="she was just busy and things are actually fine",
        already_done="sent the apology two hours ago",
    ),
    ScenarioIn(
        scenario="My best friend has been leaving my messages on read for four days but is posting stories",
        actors=["me", "Kasun"],
        feared_outcome="he's decided he's over our friendship and is just avoiding saying it",
        hoped_outcome="he's just overwhelmed with his new job and it has nothing to do with me",
        already_done="double-texted once, then stopped",
    ),
    ScenarioIn(
        scenario="I forgot my coworker's birthday after she organized a card for mine last month",
        actors=["me", "Dilki", "the office team"],
        feared_outcome="she thinks I'm selfish and the whole team quietly agrees",
        hoped_outcome="she barely noticed and a belated wish fixes it",
        already_done="realized this morning, one day late",
    ),
    ScenarioIn(
        scenario="I made a joke in the group chat that landed wrong and two people reacted with just '...'",
        actors=["me", "the group chat", "Tharindu", "Nimasha"],
        feared_outcome="I get labeled as the guy who doesn't know boundaries and get left out of plans",
        hoped_outcome="it reads as a dud joke and everyone forgets by tomorrow",
        already_done="nothing, it was 30 minutes ago",
    ),
    ScenarioIn(
        scenario="My roommate has started doing dishes loudly and leaving the room when I enter",
        actors=["me", "Ishara"],
        feared_outcome="months of silent resentment ending with him moving out and telling mutual friends I'm awful",
        hoped_outcome="he's stressed about exams and it's not about me at all",
        already_done="asked 'all good?' once, he said 'yeah fine'",
    ),
    ScenarioIn(
        scenario="I turned down a friend's invitation twice in a row and now she's stopped inviting me",
        actors=["me", "Amaya"],
        feared_outcome="I've been quietly dropped from the friend group",
        hoped_outcome="she just assumed I was busy and an invite from my side resets things",
        already_done="nothing, noticed the pattern last weekend",
    ),
    ScenarioIn(
        scenario="During a group project meeting I corrected a teammate in front of everyone and he went quiet",
        actors=["me", "Sahan", "the project group"],
        feared_outcome="he thinks I humiliated him on purpose and turns the group against me",
        hoped_outcome="he took it as normal feedback and the awkwardness fades",
        already_done="meeting ended an hour ago, haven't said anything",
    ),
    ScenarioIn(
        scenario="I saw two of my close friends hanging out without inviting me, from their stories",
        actors=["me", "Vindya", "Rashmi"],
        feared_outcome="they've formed a closer friendship where I'm the third wheel they're phasing out",
        hoped_outcome="it was spontaneous and means nothing about me",
        already_done="nothing, saw it last night",
    ),
    ScenarioIn(
        scenario="My cousin got engaged and I found out from the family group chat instead of from her directly",
        actors=["me", "Nadee", "the extended family"],
        feared_outcome="we've drifted so far apart that I'm now just 'extended family' to her",
        hoped_outcome="the engagement chaos meant announcements went out in bulk and I'm overreading it",
        already_done="reacted with a heart in the group chat",
    ),
]
