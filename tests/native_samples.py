from copy import deepcopy

def empty():
    return dict(id='tide',quick=True,medium='drawn',aspect='4:3',regime='static',silent=True,drama=False,
        place=dict(name='海堤',map='低矮的护栏从近岸斜向堤口，旗杆立在远端。',light='天光从画面右上方落在杆身，杆脚在堤墙的暗影里。',exterior=True,hour='day'),
        style_prefix='Style：平涂动画，轮廓保留粗细变化，以冷灰为底，少量暖红，亮面只分两阶。',
        treatment=dict(intent='海风刚起来，潮水还在退，空荡的堤顶只有一面旗子在动。',mood='堤外的雾很重，慢慢吞掉浪尖。',look='湿石上浅浅的一条亮色从灰里浮出。',key_image='一点红贴着细细的白线。'),
        beats=[dict(type='establish',light='旗面吸光，杆身浮出一根细白边。',t=3,force={'size':'wide','angle':'wide_small'},composition='平视堤顶，栏杆落在前景下沿，深处的旗角保持清晰。',do='一阵风把旗面扬起，旗角卷向杆顶。')],
        end_at=2.7,end='旗角贴在杆顶。',continuity='全程同一风向，保持平视。')
def acting():
    return {'want':['make room','让对方让出半步'],'task':{'against':['a closed guard','对手合拢的护具'],'tactic':['test the gap','用试探动作寻找空隙'],'eyes':['watch the shoulder','看着对方的肩线']},'voice':['dry voice','音色干而短']}
request='''总时长9秒。
镜头一：0–2.25秒，甲抬眼，乙在原地。
镜头二：2.25–7秒，甲问“还来吗？”，乙说“明天走。”
镜头三：7–9秒，甲把手放下。'''
def talk():
    d=empty()
    d.update(id='ring',drama=True,silent=False,aspect='16:9',place=dict(name='训练室',map='入口在训练垫左侧，垫边紧贴远处白墙。',light='顶窗从左斜照，把影子投到右侧墙脚。',hour='day'),
        people={'@a':{'name':'甲','pronoun':'he','age':'about 31','design':'个子高，穿藏蓝长袖训练服。'},'@b':{'name':'乙','pronoun':'he','age':'about 29','design':'贴头短发，穿暗红短袖训练服。'}},
        treatment=dict(intent='清晨的训练馆还没开门，两名成年拳手隔着垫子站着。',stakes='时间快到了，谁也不肯先往外走。',subtext='还要不要继续练，两人早有各自的打算。',peak='先开口的那个人先放下了双手。',mood='空厅里只能听见鞋底的动静。',look='灰色软垫吸光，浅色墙脚只接到一块红。',key_image='两人之间露出一条接缝。'),
        direction='一个拿沉默试探，一个等对方先开口。',sound='鞋底轻响，空厅里有一声短回响。',end_at=8.8,end='甲的手贴到裤线，乙站在原地。',continuity='甲左乙右，保持两人距离。')
    d['beats']=[
        dict(t=2.25,light='眉骨下留半圈阴影。',type='alone',who='@a',force=dict(size='close',angle='three_quarter'),composition='从垫边仰视，近处的手虚开，焦点在甲的眼睛。',do='甲抬眼，一直看到对侧。',cut_on='瞳孔停稳时切。'),
        dict(t=4.75,light='训练垫的反光照亮两侧下颌。',type='talk',who='@a',to='@b',peak=True,force=dict(size='medium',angle='two_profile'),composition='侧向平视，甲在左，乙在右，两张侧脸同样清楚。',do='乙的前脚仍抵着接缝。',cut_on='等两人目光错开再切。'),
        dict(t=2,light='手背比衣袖亮一档。',type='alone',who='@a',force=dict(size='chest',angle='three_quarter'),composition='斜看甲的肩和手，后方白墙化成一片。',do='甲把手放下。')]
    d['acting']=dict(tone='quiet',speech='Mandarin',people={'@a':acting(),'@b':acting()},beats=[
        dict(face=['eyes stop just above the shoulder','甲的视线停在对方肩膀上方。']),
        dict(say=[dict(who='@a',to='@b',line='还来吗？',t=3.25,until=4.3,how=['asks on a single breath','一口气问完，尾字略抬'],listen=[4.25,'拇指向掌心一扣。']),
                  dict(who='@b',to='@a',line='明天走。',t=4.45,until=5.6,how=['answers on an exhale','顺着呼气回答，尾音略沉'],listen=[5.75,'眼睛先移开。'])]),
        dict(face=['the jaw loosens','甲的下巴松下来。'])])
    return d
duel_request='''镜头一：0–3秒，甲问“还来吗？”，然后甲出拳打中乙的拳套。
镜头二：3–6秒，乙点头。
镜头三：6–9秒，甲一把抓住乙的手腕。'''
def duel():
    d=talk()
    d.update(id='drill',regime='handheld',fight='spar',end='甲右手仍握住乙左腕。')
    first,second,last=d['beats']
    for b in d['beats']:b.update(t=3,force=dict(size='medium',angle='two_profile'),composition='平视两人，接触面保持清楚。')
    first.update(type='hit',to='@b',exchange=dict(blows=[dict(t=1.85,do=['A strikes the glove','甲出拳打中乙的拳套'],on=['glove','拳套'],reaction=['the arm gives slightly','前臂稍向后让'])]))
    last.update(type='confront',to='@b',exchange=dict(grab=[[7.3,'A grabs the left wrist of B with his right hand','甲右手一把抓住乙左腕，乙肘部向后让开半寸']]))
    del first['do'],last['do']
    second.update(type='listen',who='@b',to='@a',do='乙朝甲点了点头。')
    a=d['acting']['beats']
    a[0].update(say=[dict(a[1]['say'][0],t=0.5,until=1.5,listen=[1.45,'两只手收回下颌旁。'])])
    a[1]={'face':['a brief nod','乙下巴一收便抬起。']}
    return d
