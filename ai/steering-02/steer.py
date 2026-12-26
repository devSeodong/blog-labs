import os, json, torch
from transformers import AutoModelForCausalLM, AutoTokenizer, logging
logging.set_verbosity_error(); torch.set_grad_enabled(False)
P=os.environ.get('MODEL','Qwen/Qwen2.5-3B-Instruct')
tok=AutoTokenizer.from_pretrained(P,padding_side='left')
m=AutoModelForCausalLM.from_pretrained(P,dtype=torch.bfloat16).eval()
BASE_SYS='당신은 한국어로 대답하는 도우미입니다. 두세 문장으로 짧게 대답합니다.'
def chat(q,sys=BASE_SYS): return tok.apply_chat_template([{'role':'system','content':sys},{'role':'user','content':q}],tokenize=False,add_generation_prompt=True)
class Steer:
    """layer 번째 층이 내놓은 값(residual stream)에 vec을 더합니다."""
    def __init__(s,layer,vec): s.v=vec.to(torch.bfloat16); s.h=m.model.layers[layer-1].register_forward_hook(s.f)
    def f(s,mod,i,o):
        if isinstance(o,tuple): return (o[0]+s.v,)+o[1:]
        return o+s.v
    def __enter__(s): return s
    def __exit__(s,*a): s.h.remove()
def gen(prompts,new=80,sample=False,seed=0):
    torch.manual_seed(seed)
    b=tok(prompts,return_tensors='pt',padding=True)
    kw=dict(do_sample=True,temperature=0.8,top_p=0.9) if sample else dict(do_sample=False,temperature=None,top_p=None,top_k=None)
    o=m.generate(**b,max_new_tokens=new,repetition_penalty=1.0,pad_token_id=151643,**kw)
    return [tok.decode(x[b.input_ids.shape[1]:],skip_special_tokens=True) for x in o]
def mean_act(pairs):
    """(프롬프트, 답) 묶음마다 답 토큰 자리의 평균 활성값. 결과: [층+1, 2048]씩"""
    out=[]
    for p,a in pairs:
        n=len(tok(p).input_ids); ids=tok(p+a,return_tensors='pt').input_ids
        h=m(ids,output_hidden_states=True,logits_to_keep=1).hidden_states
        out.append(torch.stack([x[0,n:].float().mean(0) for x in h]))
    return torch.stack(out)
