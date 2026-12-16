"""Check prompt replay on the staged Service B worker using a synthetic fixture."""
from bench import generate,tokens
import sys

def test(size):
    a=tokens[:size]
    b=[1234,312,5911]+tokens[723:1035]
    gold,_=generate("original",a,32,True)
    generate("unrelated",b,9)
    repeat,k=generate("after-switch",a,32)
    assert k>=size-8 and repeat==gold, ("interleaved prompt mismatch",size,k)
    generate("other-again",b,9)
    changed=a[:-12]+tokens[177:189]
    branch,k=generate("branch",changed,32)
    truth,_=generate("fresh-branch",changed,32,True)
    assert branch==truth and k>=size-530, ("branch mismatch",size,k)
    print('switch test passed',size,flush=True)

if __name__=='__main__':
    test(int(sys.argv[1]))
