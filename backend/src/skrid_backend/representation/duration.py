#!/usr/bin/env python3
# -*- coding: utf-8 -*-

'''Represent the duration of a note in multiple formats'''

from __future__ import annotations


##-Duration
class Duration:
    '''Represent the duration of a note, including dots.'''

    dur_str = ('w', 'h', 'q', '8', '16', '32')
    dur_int = (1, 2, 4, 8, 16, 32)
    dur_float = tuple(1 / k for k in dur_int)

    music21_dur_type = ('whole', 'half', 'quarter', 'eighth', '16th', '32nd')

    max_supported_dots = 6

    def __init__(self, dur: int | str | float | Duration | None, dots: int | None = None):
        '''
        Initiates the class.
        Tries to guess the correct type for the duration and dots.

        In:
            - dur: the duration. Three possible representations are possible.

        String representation: in ('w', 'h', 'q', '8', '16', '32').
        Integer representation: in (1, 2, 4, 8, 16, 32).
        Float representation: in (1, 1/2, 1/4, 1/8, 1/16, 1/32).

        Dots can either be provided explicitly via the ``dots`` parameter or embedded in the
        string representation (e.g. ``'qd'``). If both are provided they must match. When no dots
        are provided they default to ``0``.
        '''

        self.dur: int | None = None
        self.dots: int = 0

        if isinstance(dur, Duration):
            base = dur.dur
            inferred_dots = dur.dots
            self._set_duration(base, inferred_dots, dots)
            return

        if dur is None:
            self.dur = None
            self.dots = 0 if dots is None else dots
            if self.dots is not None and self.dots < 0:
                raise ValueError('Duration: error: argument `dots` should be positive')
            return

        if isinstance(dur, float):
            if dur in Duration.dur_int:
                self.from_int(int(dur), dots)
            else:
                self.from_float(dur, dots)

        elif isinstance(dur, int):
            self.from_int(dur, dots)

        elif isinstance(dur, str):
            self.from_str(dur, dots)

        else:
            raise ValueError('the type of `dur` is not in (int, str, float, Duration) !')

    def from_int(self, dur: int, dots: int | None = None):
        '''
        Sets `self.dur` from an int value

        In:
            - dur: the duration, should be in `Duration.dur_int`.
        '''

        if dur not in Duration.dur_int:
            raise ValueError(f'Duration: from_int: error: value "{dur}" not in allowed values')

        self._set_duration(dur, 0, dots)

    def from_str(self, dur: str, dots: int | None = None):
        '''
        Sets `self.dur` from the string value (makes the conversion to int)

        In:
            - dur: the duration, should be in `Duration.dur_str` or in `Duration.music21_dur_type`.
        '''

        inferred_dots = 0
        base_str = dur

        while base_str.endswith('d'):
            inferred_dots += 1
            base_str = base_str[:-1]

        if base_str in Duration.music21_dur_type:
            idx = Duration.music21_dur_type.index(base_str)
            base_str = Duration.dur_str[idx]

        if base_str not in Duration.dur_str:
            raise ValueError(f'Duration: from_str: error: value "{base_str}" not in allowed values')

        idx = Duration.dur_str.index(base_str)
        base = Duration.dur_int[idx]

        self._set_duration(base, inferred_dots, dots)

    def from_float(self, dur: float, dots: int | None = None):
        '''
        Sets `self.dur` from the float value (makes the conversion to int)

        In:
            - dur: the duration, should correspond to a value in `Duration.dur_float`
              potentially modified by dots.
        '''

        base, inferred_dots = self._match_float(dur)
        self._set_duration(base, inferred_dots, dots)

    def to_int(self) -> int:
        '''Returns the duration, represented as an integer (base value).'''

        return self.dur

    def to_str(self, include_dots: bool = False) -> str:
        '''Returns the duration, represented as a string.'''

        if self.dur is None:
            raise ValueError('Duration: cannot convert `None` duration to string')

        idx = Duration.dur_int.index(self.dur)
        ret = Duration.dur_str[idx]

        if include_dots and self.dots:
            ret += 'd' * self.dots

        return ret

    def to_float(self) -> float:
        '''Returns the duration, represented as a float, taking dots into account.'''

        if self.dur is None:
            raise ValueError('Duration: cannot convert `None` duration to float')

        idx = Duration.dur_int.index(self.dur)
        base_float = Duration.dur_float[idx]
        return Duration._apply_dots(base_float, self.dots)

    def is_none(self) -> bool:
        '''Returns True if the duration is None.'''

        return self.dur is None

    def _set_duration(self, base: int, inferred_dots: int, explicit_dots: int | None):
        if base not in Duration.dur_int and base is not None:
            raise ValueError(f'Duration: error: value "{base}" not in allowed values')

        if explicit_dots is not None and explicit_dots < 0:
            raise ValueError('Duration: error: argument `dots` should be positive')

        if inferred_dots < 0:
            raise ValueError('Duration: error: inferred dots should be positive')

        if explicit_dots is not None and inferred_dots and explicit_dots != inferred_dots:
            raise ValueError('Duration: conflicting dot definitions provided')

        self.dur = base
        self.dots = inferred_dots if explicit_dots is None else explicit_dots

    @staticmethod
    def _apply_dots(base_float: float, dots: int) -> float:
        ret = base_float
        for i in range(dots):
            ret += base_float / (2 ** (i + 1))
        return ret

    def _match_float(self, dur: float) -> tuple[int, int]:
        for idx, base_float in enumerate(Duration.dur_float):
            for dots in range(Duration.max_supported_dots + 1):
                if abs(Duration._apply_dots(base_float, dots) - dur) < 1e-6:
                    return Duration.dur_int[idx], dots

        raise ValueError(f'Duration: from_float: error: value "{dur}" not in allowed values')

    def __eq__(self, other) -> bool:
        if not isinstance(other, Duration):
            return NotImplemented
        return self.dur == other.dur and self.dots == other.dots

    def __repr__(self) -> str:
        '''Makes a representation of the duration, using the string format.'''

        return self.to_str(include_dots=True)
