# Helpers that imitate the parts of the Anthropic SDK that main.py reads.
# They let the tests script a conversation with Claude without any network call.
from types import SimpleNamespace


# A text block, as found in response.content.
def text_block(text):
    return SimpleNamespace(type="text", text=text)


# A tool_use block: Claude asking the app to run a tool.
def tool_use_block(tool_id, name, **args):
    return SimpleNamespace(type="tool_use", id=tool_id, name=name, input=args)


# A response where Claude is finished and answers with text.
def final(text):
    return SimpleNamespace(stop_reason="end_turn", content=[text_block(text)])


# A response where Claude asks for one or more tools to be run.
def wants_tools(*blocks):
    return SimpleNamespace(stop_reason="tool_use", content=list(blocks))


# A response that ends for another reason (for example "refusal" or
# "max_tokens"), with optional text. With no text, content is empty.
def stopped(reason, text=None):
    content = [text_block(text)] if text else []
    return SimpleNamespace(stop_reason=reason, content=content)


# Stands in for anthropic.Anthropic(): returns the scripted responses in order.
# If a scripted item is an exception, it is raised instead of returned.
class FakeClaude:
    def __init__(self, *script):
        self._script = list(script)
        self.calls = []        # what chat() sent, one entry per messages.create call
        self.messages = self   # so that client.messages.create(...) works

    # Imitates client.messages.create(...): records the request, then plays
    # the next scripted item.
    def create(self, **kwargs):
        # chat() keeps appending to one messages list, so store a copy of the
        # list as it was at this moment.
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})

        # Fail loudly if the code asks Claude more often than the test expected.
        if not self._script:
            raise AssertionError("Claude was called more times than the test scripted")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
