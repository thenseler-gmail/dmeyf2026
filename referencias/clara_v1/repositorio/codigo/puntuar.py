"""Worker acotado por estrategia; no escribe campañas."""
import sys
from pathlib import Path
import numpy as np
from runtime import read,predict_direct
if __name__=='__main__':
    folder=Path(sys.argv[1]);x=np.load(folder/'matrix.npy',mmap_mode='r')
    np.save(folder/'scores.npy',predict_direct(read(folder/'models.json'),x))
