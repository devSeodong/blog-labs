"""python 01_train_doodles.py <ae|vae> <k>  → models/<종류><k>.pt"""
import os, sys, time
import torch
from doodle_ae import AE, load, train

kind, k = sys.argv[1], int(sys.argv[2])
torch.set_num_threads(int(os.environ.get("THREADS", 4)))
torch.manual_seed(0)
m = AE(k, kind == "vae"); t = time.time()
l = train(m, load()[:100000])
os.makedirs("models", exist_ok=True)
torch.save({"model": m.state_dict(), "sec": time.time() - t}, f"models/{kind}{k}.pt")
print(kind, k, "loss", round(l, 1), "sec", round(time.time() - t))
