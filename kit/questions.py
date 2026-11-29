"""The question library: every question a test can ask, with its scale.

A test definition names questions by id ("bass_amount", "overall", ...). The wording and scales here are the
ones the System D test used on paper and on the phone form, so results stay comparable between tests.
A test can add its own questions under "questions" in its definition, in the same shape.
"""

AMOUNT = dict(kind='amount', values=[-2, -1, 0, 1, 2],
              labels=['far too little', 'too little', 'just right', 'too much', 'far too much'])


def q15(lo, hi):
    return dict(kind='q15', values=[1, 2, 3, 4, 5], labels=['1', '2', '3', '4', '5'], lo=lo, hi=hi)


OVERALL = dict(kind='overall', values=list(range(11)), labels=[str(v) for v in range(11)],
               lo='0 = as bad as you can imagine', hi='10 = as good as you can imagine')

# Rated per track (rate parts) or per sample (blind parts).
RATING = {
    'bass_amount':   dict(title='Bass amount', scale=AMOUNT),
    'bass_quality':  dict(title='Bass quality', scale=q15('1 boomy, muddy', '5 tight, clean')),
    'natural':       dict(title='Midrange: voices and instruments sound natural', scale=q15('1 not at all', '5 completely')),
    'treble_amount': dict(title='Treble amount', scale=AMOUNT),
    'treble_smooth': dict(title='Treble smoothness', scale=q15('1 harsh, sharp "s" sounds', '5 smooth')),
    'clarity':       dict(title='Clarity', scale=q15('1 muffled, blurred', '5 clear, detailed')),
    'overall':       dict(title='Overall sound quality', scale=OVERALL),
}

# Asked once per listener, before the first part.
LISTENER = {
    'hearing':      dict(title='Do you have any known hearing problems?', values=['no', 'yes'], labels=['No', 'Yes'],
                         follow_up=dict(when='yes', key='hearing_note', title='Which?')),
    'experience':   dict(title='Listening experience', values=['none', 'music', 'audio'],
                         labels=['None', 'I play music', 'I work with audio or study acoustics']),
    'group_member': dict(title='Have you worked on this loudspeaker?', values=['no', 'yes'], labels=['No', 'Yes']),
}

# Free text at the end.
CLOSING = {
    'last_change': dict(title='If you could change one thing about how this loudspeaker sounds, what would it be?',
                        hint='Optional, but very helpful.', csv_item='last'),
}
