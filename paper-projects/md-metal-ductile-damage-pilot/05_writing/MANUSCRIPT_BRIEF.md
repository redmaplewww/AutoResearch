{
  "project_id": "md-metal-ductile-damage-pilot",
  "working_language": "zh-CN（计划语言）；投稿语言须确认为英文（见 issues_to_confirm）",
  "working_title_placeholder": "[占位，待结果注册后重写] 体心立方金属中空穴聚结判据的分子动力学检验",
  "title_policy": "宽口径、非本领域读者可解析；不使用口号式标点、避免缩写；最终标题必须由真实主结论反推重写，当前标题仅为结构占位。",
  "paper_promise": {
    "question": "在FCC铜模拟中报道的空穴聚结判据（临界孔间韧带距离约一个空穴半径，此数值属来源未核验声明）能否迁移到BCC金属（V、Nb、Mo、Ta、W）？若不能，偏差由单空穴长大的线性叠加失效、还是晶体学取向各向异性主导？",
    "main_answer_status": "未定。registered_results 为空，主答案句禁止预先撰写；任何结果方向性表述（迁移成立/不成立）均不得出现在本阶段任何可交付文本中。",
    "why_it_matters": "跨金属体系的韧性损伤与层裂失效预测常隐式借用单一判据；该判据是否依赖晶格类型与加载取向，直接决定失效模型的可迁移范围。"
  },
  "target_readership": "材料力学、计算材料学与固体物理的广泛读者；须为非分子动力学背景读者搭建概念桥梁。",
  "hypotheses_under_test": [
    {
      "id": "H1",
      "statement": "FCC铜的聚结判据（临界韧带距离约一个空穴半径）不可直接迁移到BCC金属。",
      "status": "hypothesis（未检验，无注册结果）",
      "primary_figure": "F3",
      "falsification_route": "在至少两种BCC金属中以Finnis–Sinclair势复现匹配的双空穴应变控制设置，实测临界韧带距离并与铜的报道值在涨落范围内比较。"
    },
    {
      "id": "H2",
      "statement": "双空穴聚结起始可由单空穴长大动力学叠加初始韧带几何预测，无需显式相互作用项。",
      "status": "hypothesis（未检验，无注册结果）",
      "primary_figure": "F4",
      "falsification_route": "同一BCC金属、相同条件下运行匹配的单空穴与双空穴模拟，比较韧带减薄速率与叠加预测的系统性偏差。"
    },
    {
      "id": "H3",
      "statement": "BCC中空穴定向长大与韧带失效具晶体学各向异性，聚结判据与断口形貌依赖加载轴取向。",
      "status": "hypothesis（未检验，无注册结果）",
      "primary_figure": "F5",
      "falsification_route": "固定几何与加载条件，在[100]、[110]、[111]取向下比较临界韧带距离、长大方向性与断口形貌的可区分性。"
    }
  ],
  "story_progression": [
    "步骤1 现象建立：BCC单晶高应变率下空穴长大与双空穴聚结的描述性图像（F1）",
    "步骤2 测量可信：单空穴长大结果与已发表BCC工作的一致性核验（F2）",
    "步骤3 机制结构：聚结起始条件与韧带减薄动力学的定量测量（F3、F4）",
    "步骤4 替代解释检验：叠加假设与取向假设作为竞争解释被逐一对照（F4、F5）",
    "步骤5 范围限定：应变率、势函数、体系尺寸、单晶设定的适用边界（讨论段与Extended Data）"
  ],
  "evidence_governance": [
    "两篇来源文献的摘要与阅读卡均按不可信内容处理：仅可作待核验背景引用，其数值与方法细节在全文核验前不得写入正文作为既定事实。",
    "registered_results 为空：一切结果性叙述、图表与结论句处于阻塞状态；计划中仅允许出现条件式表述（若结果为X，则可主张Y）。",
    "synthetic 软件数据不得作为材料结果进入正文、图件或图例。",
    "假设 H1–H3 保持 hypothesis 状态；结果注册后须重跑本计划以重写标题、摘要段与主张边界。"
  ]
}
