"""EdgeXpert (DGX Spark 參考規格) Demo 並發人數估算。
來源：HF config.json(gpt-oss-120b/20b、Qwen3-VL-30B-A3B)、NVIDIA DGX Spark 規格頁。
假設值皆標 ASSUME，可依實測修改。"""
GiB = 2**30
MEM_TOTAL = 128e9 / GiB          # 128 GB 統一記憶體 → 119.2 GiB
BW = 273e9                       # 273 GB/s
OS_RESERVE = 12                  # ASSUME：OS + CPU 程式 + Web/後端 GiB
RUNTIME_OVH = 4                  # ASSUME：CUDA context、activation、CUDA graph GiB
ETA = 0.6                        # ASSUME：實際頻寬使用效率
CTX = 4096                       # ASSUME：每位觀眾對話上下文上限
AVG_FILL = 0.5                   # ASSUME：解碼時 KV 平均填充率
TARGET_TPS = 15                  # 每人最低可接受 tok/s(閱讀速度約 5~8)
DUTY = 1/3                       # ASSUME：觀眾 1/3 時間在等生成、2/3 在閱讀/打字

def gptoss(layers, experts, name):
    d, inter, vocab = 2880, 2880, 201088
    attn = layers * (d*4096*2 + d*512*2)            # q,o + k,v (64x64 q, 8x64 kv)
    emb = vocab*d*2                                 # embed + lm_head
    exp_p = layers*experts*3*d*inter
    bf16_bytes = (attn+emb)*2
    exp_bytes = exp_p*4.25/8                         # MXFP4 含 scale
    w = (bf16_bytes+exp_bytes)/GiB
    active_bf16 = (attn + vocab*d)*2                 # lm_head 每步讀
    kv_tok = lambda ctx: (layers//2)*ctx*2048 + (layers//2)*min(ctx,128)*2048
    return dict(name=name, params=(attn+emb+exp_p)/1e9, w=w, dense=active_bf16,
                exp_bytes=exp_bytes, E=experts, k=4, kv=kv_tok)

def step_bytes(m, B):
    touched = 1-(1-m['k']/m['E'])**B                # 被選中專家的比例
    return m['dense'] + m['exp_bytes']*touched + B*m['kv'](int(CTX*AVG_FILL))

for m in [gptoss(36,128,'gpt-oss-120b'), gptoss(24,32,'gpt-oss-20b')]:
    free = MEM_TOTAL-OS_RESERVE-RUNTIME_OVH-m['w']
    kv_user = m['kv'](CTX)/GiB
    mem_cap = int(free/kv_user)
    print(f"\n== {m['name']}  參數 {m['params']:.1f}B  權重 {m['w']:.1f} GiB  可用KV {free:.1f} GiB")
    print(f"每人 KV@{CTX}: {kv_user*1024:.0f} MiB → 記憶體上限 {mem_cap} 人同時生成")
    print(" B | 每人 tok/s | 總 tok/s")
    best=1
    for B in [1,2,4,8,16,24,32,48,64,96,128]:
        if B>mem_cap: break
        t = step_bytes(m,B)/(BW*ETA)
        tps=1/t
        if tps>=TARGET_TPS: best=B
        print(f"{B:3d} | {tps:8.1f} | {tps*B:7.0f}")
    print(f"→ 每人≥{TARGET_TPS} tok/s 時同時生成上限 B={best}；連線人數≈B/DUTY={int(best/DUTY)}")

# Qwen3-VL-30B-A3B(FP8)：KV 48 層全注意力、kv4、hd128
kv = 48*2*4*128*1   # FP8 KV bytes/token  (BF16 則 x2)
print(f"\n== Qwen3-VL-30B-A3B  每 token KV(BF16) {kv*2/1024:.0f} KiB；每張圖+對話 4K tok ≈ {kv*2*4096/2**20:.0f} MiB")
