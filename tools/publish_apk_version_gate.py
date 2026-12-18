#!/usr/bin/env python3
"""Refuse to publish an APK whose versionCode is not newer than the one already published.

Prints the versionCode/versionName going IN and coming OUT, read with aapt2 from the files
themselves. Exit 1 on a downgrade or a tie, 2 on a bad argument.
  python3 publish_apk_version_gate.py NEW.apk --current-file OLD.apk
  python3 publish_apk_version_gate.py NEW.apk --current-url https://...
"""
import os,re,sys,subprocess,urllib.request,tempfile
AAPT='/tmp/android-sdk/build-tools/34.0.0/aapt2'
def ver(p):
    out=subprocess.run([AAPT,'dump','badging',p],capture_output=True,text=True).stdout.splitlines()
    line=out[0] if out else ''
    c=re.search(r"versionCode='(\d+)'",line); n=re.search(r"versionName='([^']*)'",line)
    return (int(c.group(1)) if c else None, n.group(1) if n else None)
def main():
    a=sys.argv[1:]
    if not a: print(__doc__); return 2
    new=a[0]; cur_file=None; cur_url=None
    i=1
    while i<len(a):
        if a[i]=='--current-file': cur_file=a[i+1]; i+=2
        elif a[i]=='--current-url': cur_url=a[i+1]; i+=2
        else: print('unknown arg',a[i]); return 2
    nc,nn=ver(new)
    print('going IN : %s versionCode=%s versionName=%s' % (new,nc,nn))
    if cur_url:
        tmp=os.path.join(tempfile.mkdtemp(),'current.apk')
        urllib.request.urlretrieve(cur_url,tmp); cur_file=tmp
    if cur_file:
        oc,on=ver(cur_file)
        print('coming OUT: %s versionCode=%s versionName=%s' % (cur_file,oc,on))
        if nc is None or oc is None or nc<=oc:
            print('PUBLISH REFUSED: %s/%s is not newer than %s/%s' % (nc,nn,oc,on)); return 1
        print('OK: %s/%s replaces %s/%s' % (nc,nn,oc,on))
    return 0
if __name__=='__main__': sys.exit(main())
