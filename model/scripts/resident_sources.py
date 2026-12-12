"""Original resident prop assets stored by their project-facing names."""
from pathlib import Path
base=Path(__file__).resolve().parents[1]
models={
    'family':base/'引用模型_Mint_九十年代家用轿车.glb',
    'luxury':base/'引用模型_Mint_九十年代豪华轿车.glb',
    'wheelie':base/'引用模型_Mint_带轮翻盖分类垃圾桶.glb',
}
