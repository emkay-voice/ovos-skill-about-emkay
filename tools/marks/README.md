# The two Marks

`marks.py` renders `gui/images/mark1.jpg` and `mark2.jpg` in Blender. The models are the ones that hide in the photos of
[the Nugget](https://github.com/emkay-voice/nugget) (`tools/stowaways/guests.py`), here in colour and without the moustache.

    pip install bpy ezdxf numpy pillow
    # beside marks.py: the Nugget's guests.py, and from MycroftAI/hardware-mycroft-mark-1 (Plastics/)
    #   3D print/housing bottom 1.21.STL                        as m1-bottom.stl
    #   3D print/top housing 1.21.STL                           as m1-top.stl
    #   Laser cut/Mycroft front plate cutting lines 1.21.dxf    as m1-front.dxf
    python marks.py mark1 96 960
    python marks.py mark2 96 960

About two minutes each on two cores.
