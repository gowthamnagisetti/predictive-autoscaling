"""Optional CPU Transformer. Fit on synthetic ramps for a wiring demo."""
import math
import torch
from torch import nn

def network():
    layer = nn.TransformerEncoderLayer(16, 2, 32, dropout=0, batch_first=True)
    return nn.Sequential(nn.Linear(2, 16), nn.TransformerEncoder(layer, 1), nn.Linear(16, 1))

def features(x):
    positions = torch.linspace(-1, 1, 12).expand_as(x)
    return torch.stack([x / 100, positions], dim=-1)

def load():
    net = network()
    net.load_state_dict(torch.load("weights.pt", map_location="cpu", weights_only=True))
    net.eval()
    @torch.no_grad()
    def forecast(values):
        if len(values) < 12:
            raise ValueError("Waiting for history")
        x = torch.tensor([values[-12:]], dtype=torch.float32)
        return max(0, min(values[-1]*2, 100*net(features(x))[0,-1,0].item()))
    return forecast

if __name__ == "__main__":
    torch.manual_seed(42)
    torch.set_num_threads(1)
    net = network()
    opt = torch.optim.Adam(net.parameters(), lr=.003)
    for step in range(500):
        phase = torch.rand(64,1)*2*math.pi
        t = torch.arange(15)*(torch.rand(64,1)*.18+.04)
        data = (torch.rand(64,1)*85+10)*(1+torch.sin(t+phase))/2
        pred = net(features(data[:,:12]))[:,-1,0]
        loss = (pred-data[:,14]/100).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    torch.save(net.state_dict(), "weights.pt")
    print(load()([float(i) for i in range(12)]))
