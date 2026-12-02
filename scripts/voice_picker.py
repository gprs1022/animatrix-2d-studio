"""Audition Hindi presets and save character assignments in an editable project."""
import json
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import wave
import winsound

from neural_voices import MODELS, model_path, synthesize

from hindi_voices import PRESETS, SAMPLE, samples


OPTIONS = {k:(v[0]+" · न्यूरल",v[1]) for k,v in MODELS.items()}
OPTIONS.update({k:(v[0],v[1]+" · सिंथेटिक शैली") for k,v in PRESETS.items()})


def assignment(project, character, voice):
    if voice not in OPTIONS:
        raise ValueError("Unknown voice")
    if "cast" in project:
        project["cast"][character] = voice
    else:
        project.get("project",project)["characters"][character]["voice"] = voice


def main():
    root=tk.Tk()
    root.title("Animatrix · हिंदी आवाज़ें")
    panel=ttk.Frame(root,padding=18)
    panel.grid(sticky="nsew")
    group=tk.StringVar(value="पुरुष")
    voice=tk.StringVar()
    character=tk.StringVar()
    status=tk.StringVar(value="आवाज़ सुनें, फिर अपने प्रोजेक्ट में किरदार चुनें।")
    project={}
    path=None
    temp=tempfile.TemporaryDirectory()
    groups=list(dict.fromkeys(v[1] for v in OPTIONS.values()))
    def combo(row,label,var,values):
        ttk.Label(panel,text=label).grid(row=row,column=0,sticky="w")
        box=ttk.Combobox(panel,textvariable=var,values=values,state="readonly",width=32)
        box.grid(row=row,column=1,pady=4,sticky="ew")
        return box
    groupbox=combo(0,"समूह",group,groups)
    voicebox=combo(1,"आवाज़",voice,[])
    def refresh(*args):
        values=[v[0] for v in OPTIONS.values() if v[1]==group.get()]
        voicebox["values"]=values
        voice.set(values[0])
    groupbox.bind("<<ComboboxSelected>>",refresh)
    refresh()
    line=ttk.Entry(panel,width=62)
    line.insert(0,SAMPLE)
    line.grid(row=2,columnspan=2,pady=8)
    def selected():
        return next(k for k,v in OPTIONS.items() if v[0]==voice.get())
    def preview():
        try:
            winsound.PlaySound(None,0)
            key=selected()
            pcm=(synthesize if key in MODELS else samples)(key,line.get())
            filename=Path(temp.name)/"preview.wav"
            with wave.open(str(filename),"wb") as f:
                f.setparams((1,2,24000,0,"NONE","not compressed"))
                f.writeframes(pcm.tobytes())
            winsound.PlaySound(str(filename),winsound.SND_FILENAME|winsound.SND_ASYNC)
            status.set(voice.get()+" · "+selected())
        except Exception as exc:
            messagebox.showerror("Preview",str(exc))
    ttk.Button(panel,text="▶ हिंदी नमूना सुनें",command=preview).grid(row=3,columnspan=2)
    chars=combo(5,"किरदार",character,[])
    def load():
        nonlocal path,project
        picked=filedialog.askopenfilename(filetypes=[("Animatrix project","*.json")])
        if not picked:
            return
        try:
            data=json.loads(Path(picked).read_text(encoding="utf-8-sig"))
            keys=list(data["cast"] if "cast" in data else data.get("project",data)["characters"])
            if not keys:
                raise ValueError("Project contains no characters")
            path,project=Path(picked),data
            chars["values"]=keys
            character.set(keys[0])
            status.set(path.name)
        except Exception as exc:
            messagebox.showerror("Project",str(exc))
    def save():
        if path is None:
            load()
        if path is None:
            return
        try:
            assignment(project,character.get(),selected())
            with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False,encoding="utf-8") as f:
                json.dump(project,f,ensure_ascii=False,indent=2)
            Path(f.name).replace(path)
            status.set(character.get()+" → "+voice.get()+" · सहेजा गया")
        except Exception as exc:
            messagebox.showerror("Save",str(exc))
    ttk.Button(panel,text="प्रोजेक्ट खोलें",command=load).grid(row=4,columnspan=2,pady=8)
    ttk.Button(panel,text="किरदार की आवाज़ सहेजें",command=save).grid(row=6,columnspan=2,pady=6)
    ttk.Label(panel,textvariable=status).grid(row=7,columnspan=2)
    root.mainloop()
    winsound.PlaySound(None,0)
    temp.cleanup()


if __name__=="__main__":
    main()
