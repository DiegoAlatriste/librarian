class Pipeline(object):
    def __init__(self, steps, verbose=False):
        self.steps = steps
        self._validate_steps()
        self.verbose = verbose

    def _iter(self):
        """
        Generate (idx, trans) tuples from self.steps
        """
        for idx, transformer in enumerate(self.steps):
            yield idx, transformer

    def __len__(self):
        """
        Returns the length of the Pipeline
        """
        return len(self.steps)

    def _validate_steps(self):
        for t in self.steps:
            if not hasattr(t, "transform"):
                raise TypeError("All intermediate steps should be "
                                "transformers and implement a transform method"
                                "'%s' (type %s) doesn't" % (t, type(t)))

    def _log_message(self, step_idx):
        if not self.verbose:
            return None
        step = self.steps[step_idx]
        return '(step %d of %d) Processing <%s>' % (step_idx + 1, len(self.steps), type(step).__name__)

    def transform(self, input_value):
        output = input_value
        for _, transform in self._iter():
            output = transform.transform(output)
        return output
