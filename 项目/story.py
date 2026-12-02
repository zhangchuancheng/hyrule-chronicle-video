"""《海拉鲁的三种命运》的画面标题、逐句口播和路线索引。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Scene:
    key: str
    route: str
    title: str
    subtitle: str
    art: str
    lines: tuple[str, ...]


def scene(key, route, title, subtitle, art, *lines):
    return Scene(key, route, title, subtitle, art, lines)


SCENES = [
    scene("opening", "origin", "海拉鲁的\n三种命运", "塞尔达传说 · 故事编年史", "D5",
          "林克已经救过海拉鲁了。可他回到庭院，眼前的公主还没经历过那场决战。",
          "同一场冒险，为什么会留下三个不同的世界？"),
    scene("sky", "origin", "御天之剑", "Skyward Sword", "A0",
          "把时间拨回云海之上。龙卷风卷走了塞尔达，林克第一次从故乡跳向大地。",
          "这趟旅程里，女神之剑被锻造成大师之剑。海拉鲁王国的建立，还要再过些年。"),
    scene("minish", "origin", "缩小帽", "The Minish Cap", "B0",
          "后来，风之魔人把公主变成石像。林克缩到草叶那么小，请小人族帮忙修剑。",
          "这条故事里诞生了另一把剑，四支剑。"),
    scene("four", "origin", "四支剑", "Four Swords", "B1",
          "等到魔人挣脱封印，另一代林克拔起四支剑。一个人分成四个，一起救回公主。"),
    scene("ocarina", "origin", "时之笛", "Ocarina of Time", "A1",
          "真正的岔路出现在时之笛。森林少年拔出大师之剑，再睁开眼，已经过去七年。",
          "加侬多夫掌控着海拉鲁。长大的林克唤醒贤者，迎来决战。"),
    scene("split", "map", "同一场决战", "时之勇者的三种历史", "",
          "假如勇者败北，加侬夺得完整的三角力量。",
          "如果林克打赢了，公主就把他送回童年。少年线跟着林克，看他回家后遇到了什么。成年线留在他救下的海拉鲁，看勇者离开后，王国又发生了什么。"),
    scene("majora", "child", "姆吉拉的假面", "Majora’s Mask", "A2",
          "先看少年线。林克向年幼的公主示警，后来在寻找朋友的路上误入塔尔米纳。",
          "月亮三天后就要坠落。他一次次吹响笛子，回到第一天，救下这座小镇。"),
    scene("twilight", "child", "黄昏公主", "Twilight Princess", "B2",
          "许多年后，暮光吞没村庄。一位牧童闯进去，变成一匹狼。",
          "他和米多娜一起穿过光与影，救回两个世界。"),
    scene("fourplus", "child", "四支剑＋", "Four Swords Adventures", "B3",
          "这条线上，四支剑还会再出鞘。四个林克追查暗影林克，最后把持有三叉戟的加侬封进剑里。"),
    scene("wind", "adult", "风之杖", "The Wind Waker", "A3",
          "再看成年线。加侬卷土重来，人们盼着当年那位勇者来救他们。可林克已经回到了童年。",
          "旧王国沉入海底。多年后，一个海岛少年为了救妹妹，登上红狮子王号。"),
    scene("hourglass", "adult", "幻影沙漏", "Phantom Hourglass", "B4",
          "告别海底的旧国，林克和泰特拉继续远航。一艘幽灵船带走了她，林克跟着船长出海找人。"),
    scene("tracks", "adult", "大地的汽笛", "Spirit Tracks", "B5",
          "后人在新大陆建起了新的海拉鲁。又一代林克开着火车，载着只剩灵魂的塞尔达，沿铁轨去找她的身体。"),
    scene("past", "fall", "众神的三角力量", "A Link to the Past", "A4",
          "最后看败北线。这一次，林克输掉了时之笛的决战。加侬虽被封印，黑暗世界仍在。",
          "许多年后，一个雨夜，新的林克听见公主求救。他穿梭光暗两界，打败加侬。"),
    scene("dream", "fall", "织梦岛", "Link’s Awakening", "C0",
          "之后的航行中，林克遭遇风暴，被冲上一座岛。山顶的巨蛋里，风之鱼正在沉睡。",
          "林克想回家，就得唤醒它。可眼前这整座岛，也会随着梦醒消失。"),
    scene("seasons", "fall", "不可思议的果实", "大地之章  /  Oracle of Seasons", "C1",
          "再往后，是可以交换游玩顺序的两章冒险。大地之章里，大地的巫女被劫走，四季随之错乱。",
          "林克用四季之杖改变季节，为自己开路。"),
    scene("ages", "fall", "不可思议的果实", "时空之章  /  Oracle of Ages", "C2",
          "时空之章里，时空的巫女被附身。林克弹奏竖琴，来往于过去和现在。两章联动，还能迎战复活的加侬。"),
    scene("worlds", "fall", "众神的三角力量２", "A Link Between Worlds", "C3",
          "后来，巫师把人抓进画里。新的林克也获得了贴墙化成壁画的本领，从墙上的裂缝进入另一个王国，洛拉鲁。"),
    scene("trio", "fall", "三角力量三剑客", "Tri Force Heroes", "C4",
          "接下来这场冒险，竟然起于一套脱不下来的衣服。公主中了穿衣诅咒，三名勇者叠成人梯，一起找魔女解咒。"),
    scene("echoes", "fall", "智慧的再现", "Echoes of Wisdom", "C5",
          "当紫色裂缝吞下林克，这回轮到塞尔达出发。她用法杖再现见过的东西，架路越过裂缝，把失踪的人带回来。"),
    scene("original", "fall", "塞尔达传说", "The Legend of Zelda  /  1986 年初代", "D0",
          "王国由盛转衰，才轮到最早发售的那一作。塞尔达把智慧三角力量分成八块，少年林克逐块寻回，向加侬挑战。"),
    scene("link2", "fall", "林克的冒险", "Zelda II: The Adventure of Link", "D1",
          "同一个林克长到十六岁，得知宫里还沉睡着一位古代公主。他去寻找勇气三角力量，让她终于醒来。"),
    scene("distance", "map", "走到旷野之前", "从古老的三条历史，到遥远的时代", "",
          "那旷野之息接在哪儿？任天堂的四十周年编年史，在三条路线的末尾，都列出了同一段遥远历史。",
          "从各自的王国走到这片旷野，中间究竟发生了什么，官方仍然留白。"),
    scene("war", "wild", "封印战记", "ZELDA 无双  /  王国之泪的远古往事", "D2",
          "这段历史里，劳鲁和索尼娅建立王国。来自未来的塞尔达亲历封印战争，劳鲁以自身封住魔王。",
          "无双外传封印战记，讲的正是王国之泪回忆中的这场仗。"),
    scene("calamity", "side", "灾厄启示录", "ZELDA 无双  /  大灾厄的另一种展开", "D3",
          "再过漫长岁月，大灾厄降临。另一部无双外传里，一只小守护者穿越时间，为四英杰带来不同的结局。"),
    scene("breath", "wild", "旷野之息", "Breath of the Wild", "D4",
          "回到旷野之息的历史。四英杰已经牺牲，塞尔达在城堡里独自压制灾厄。",
          "一百年后，林克在神庙醒来。他沿着一张张照片找回记忆，再次走向海拉鲁城堡。"),
    scene("tears", "wild", "王国之泪", "Tears of the Kingdom", "A5",
          "接着，同一对林克与塞尔达走进城堡地下。魔王苏醒，公主跌入远古。",
          "她化为白龙，用漫长岁月修复大师之剑。林克抬头找到的那条龙，一直在等他。"),
    scene("elsewhere", "side", "地图之外的冒险", "独立外传", "",
          "还有一些作品，给熟悉的角色换了舞台。初代塞尔达无双让不同时代的角色相遇，海拉鲁的节奏让人踏着节拍迎敌。",
          "它们各有自己的故事。任天堂这张主系列年表给出了二十一部正篇的位置。"),
    scene("ending", "map", "回到那个庭院", "塞尔达传说 · 海拉鲁编年史", "D5",
          "再看开头那个庭院。林克记得，他和塞尔达一起救过海拉鲁。可眼前这位年幼的公主，还没经历那场决战。",
          "成年线的人们也记得那场胜利。后来加侬再次出现，他们等的，就是这个已经回到童年的少年。"),
]

ROUTES = {
    "origin": ("共同起源", "DCC386"),
    "child": ("勇者胜利 · 少年时代", "D2A8DA"),
    "adult": ("勇者胜利 · 成年时代", "72D1CC"),
    "fall": ("勇者败北", "F29E80"),
    "wild": ("旷野时代", "A7DCA2"),
    "side": ("外传", "C6B4DC"),
    "map": ("海拉鲁编年史", "E4C584"),
}

GROUPS = {
    "origin": ["sky", "minish", "four", "ocarina"],
    "child": ["majora", "twilight", "fourplus"],
    "adult": ["wind", "hourglass", "tracks"],
    "fall": ["past", "dream", ("seasons", "ages"), "worlds", "trio", "echoes", "original", "link2"],
    "wild": ["war", "breath", "tears"],
    "side": ["calamity", "elsewhere"],
}

MAIN_KEYS = {k for group in ("origin", "child", "adult", "fall", "wild")
             for entry in GROUPS[group] for k in (entry if isinstance(entry, tuple) else (entry,))
             if k != "war"}
