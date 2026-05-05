# Сравниваем ALBERT и BERT
import torch
import time
import psutil
import os
from transformers import AlbertForSequenceClassification, AlbertTokenizer, BertForSequenceClassification, BertTokenizer
from datasets import load_dataset
from torch.utils.data import DataLoader
from torch.optim import AdamW
from tqdm import tqdm
batch_size = 16
max_len = 128
epochs = 3
lr = 2e-5
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
# загружаем датасет
data = load_dataset('glue', 'sst2')
# превращаем текст в числа
def tokenize(examples, tokenizer):
    return tokenizer(examples['sentence'], padding='max_length', truncation=True, max_length=max_len)
def get_loaders(tokenizer):
    train = data['train'].map(lambda x: tokenize(x, tokenizer), batched=True)
    val = data['validation'].map(lambda x: tokenize(x, tokenizer), batched=True)
    train = train.remove_columns(['sentence', 'idx']).rename_column('label', 'labels')
    val = val.remove_columns(['sentence', 'idx']).rename_column('label', 'labels')
    train.set_format('torch', columns=['input_ids', 'attention_mask', 'labels'])
    val.set_format('torch', columns=['input_ids', 'attention_mask', 'labels'])
    return DataLoader(train, batch_size=batch_size, shuffle=True), DataLoader(val, batch_size=batch_size)
def count_params(model):
    return sum(p.numel() for p in model.parameters())
def get_mem():
    return psutil.Process(os.getpid()).memory_info().rss / 1024**2
# обучить и проверить
def train_eval(model, train_loader, val_loader, name):
    model.to(device)
    opt = AdamW(model.parameters(), lr=lr)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats()
    mem_before = get_mem()
    start_time = time.time()
    for ep in range(epochs):
        model.train()
        total_loss = 0
        for batch in tqdm(train_loader, desc=f'{name} эпоха {ep+1}'):
            batch = {k: v.to(device) for k, v in batch.items()}
            out = model(**batch)
            loss = out.loss
            total_loss += loss.item()
            loss.backward()
            opt.step()
            opt.zero_grad()
        print(f'{name} эпоха {ep+1} loss: {total_loss/len(train_loader):.4f}')
    train_time = time.time() - start_time
    if device.type == 'cuda':
        peak_mem = torch.cuda.max_memory_allocated() / 1024**2
    else:
        peak_mem = get_mem() - mem_before
    # валидация
    model.eval()
    correct = 0
    total = 0
    for batch in val_loader:
        batch = {k: v.to(device) for k, v in batch.items()}
        with torch.no_grad():
            out = model(**batch)
        preds = torch.argmax(out.logits, dim=1)
        correct += (preds == batch['labels']).sum().item()
        total += len(batch['labels'])
    acc = correct / total
    return acc, train_time, peak_mem

# загружаем модели
albert_tokenizer = AlbertTokenizer.from_pretrained('albert-base-v2')
albert_model = AlbertForSequenceClassification.from_pretrained('albert-base-v2', num_labels=2)
albert_params = count_params(albert_model)
bert_tokenizer = BertTokenizer.from_pretrained('bert-base-uncased')
bert_model = BertForSequenceClassification.from_pretrained('bert-base-uncased', num_labels=2)
bert_params = count_params(bert_model)
print(f'ALBERT параметров: {albert_params/1e6:.2f}M')
print(f'BERT параметров:   {bert_params/1e6:.2f}M')
train_albert, val_albert = get_loaders(albert_tokenizer)
train_bert, val_bert = get_loaders(bert_tokenizer)
# обучаем
albert_acc, albert_time, albert_mem = train_eval(albert_model, train_albert, val_albert, 'ALBERT')
bert_acc, bert_time, bert_mem = train_eval(bert_model, train_bert, val_bert, 'BERT')
# результаты
print(f'Параметры:      ALBERT={albert_params/1e6:.2f}  BERT={bert_params/1e6:.2f}')
print(f'Точность:             ALBERT={albert_acc:.4f}  BERT={bert_acc:.4f}')
print(f'Время обучения: ALBERT={albert_time:.1f}  BERT={bert_time:.1f}')
print(f'Память:      ALBERT={albert_mem:.1f}  BERT={bert_mem:.1f}')
