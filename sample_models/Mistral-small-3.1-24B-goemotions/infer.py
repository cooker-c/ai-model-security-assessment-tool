
"""
Standalone inference on raw text.
Usage:
    from infer import EmotionClassifier
    clf = EmotionClassifier(r"<path_to_model_dir>")
    print(clf.predict(["I am so happy today!", "This makes me angry."]))
"""
import json, os, torch, torch.nn as nn, numpy as np
import tensorflow_hub as hub
from unsloth import FastLanguageModel

class FocalLossWithAlpha(nn.Module):
    def __init__(self, alpha, gamma=2.0):
        super().__init__()
        self.register_buffer("alpha", torch.tensor(alpha, dtype=torch.float32))
        self.gamma = gamma
    def forward(self, logits, targets):
        probs = torch.sigmoid(logits)
        p_t   = probs*targets + (1-probs)*(1-targets)
        a_t   = self.alpha*targets + (1-self.alpha)*(1-targets)
        bce   = nn.functional.binary_cross_entropy_with_logits(logits, targets, reduction="none")
        return (a_t*(1-p_t)**self.gamma * bce).mean()

class MistralForMultiLabel(nn.Module):
    is_loaded_in_4bit = True
    def __init__(self, backbone, num_labels, hidden_size, embed_dim, focal_alpha):
        super().__init__()
        self.backbone   = backbone
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.projection = nn.Sequential(
            nn.Linear(embed_dim, hidden_size//2), nn.GELU(),
            nn.Linear(hidden_size//2, hidden_size),
        ).to(dev)
        self.dropout    = nn.Dropout(0.1).to(dev)
        self.classifier = nn.Linear(hidden_size, num_labels).to(dev)
        self.focal_loss = FocalLossWithAlpha(focal_alpha).to(dev)
    def forward(self, input_embeds, labels=None, **kwargs):
        B = input_embeds.size(0)
        projected = self.projection(input_embeds).unsqueeze(1)
        attn_mask = torch.ones(B, 1, device=input_embeds.device)
        outputs   = self.backbone.base_model.model.model(
            inputs_embeds=projected, attention_mask=attn_mask, output_hidden_states=True)
        logits = self.classifier(self.dropout(outputs.hidden_states[-1][:,0,:]))
        loss   = self.focal_loss(logits, labels.float()) if labels is not None else None
        return {"loss": loss, "logits": logits}

class EmotionClassifier:
    def __init__(self, model_dir: str):
        with open(f"{model_dir}/config.json") as f:
            cfg = json.load(f)
        with open(f"{model_dir}/focal_config.json") as f:
            fcfg = json.load(f)
        self.labels    = cfg["emotion_labels"]
        self.threshold = cfg.get("threshold", 0.5)
        self.device    = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        os.environ.setdefault("TFHUB_CACHE_DIR",
            "C:\\Users\\587978\\Research\\tfhub_cache")
        self.encoder = hub.load(cfg["encoder_name"])
        base_model, _ = FastLanguageModel.from_pretrained(
            model_name=cfg["model_name"], max_seq_length=2,
            load_in_4bit=True, dtype=torch.bfloat16)
        base_model = FastLanguageModel.get_peft_model(
            base_model, r=cfg["lora_rank"], lora_alpha=cfg["lora_alpha"],
            lora_dropout=cfg["lora_dropout"], bias="none",
            target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"],
            use_gradient_checkpointing="unsloth")
        self.model = MistralForMultiLabel(
            base_model, cfg["num_labels"], cfg["hidden_size"],
            cfg["embed_dim"], fcfg["focal_alpha_per_label"])
        head = torch.load(f"{model_dir}/head_weights.pt", map_location="cpu")
        self.model.projection.load_state_dict(head["projection"])
        self.model.classifier.load_state_dict(head["classifier"])
        lora_path = f"{model_dir}/lora_adapter"
        if os.path.exists(lora_path):
            self.model.backbone.load_adapter(lora_path, adapter_name="default")
        self.model.eval().to(self.device)

    def predict(self, texts: list, threshold: float = None) -> list:
        thr = threshold or self.threshold
        embs = self.encoder(texts).numpy()
        embs = torch.tensor(embs, dtype=torch.float32).to(self.device)
        with torch.no_grad():
            logits = self.model(embs)["logits"].cpu().numpy()
        probs = 1 / (1 + np.exp(-logits))
        return [
            {self.labels[j]: round(float(probs[i,j]),4)
             for j in range(len(self.labels)) if probs[i,j] >= thr}
            for i in range(len(texts))
        ]
