from ru.hse.OperationResponse import OperationResponse


class OperationException(Exception):
    def __init__(self, response: OperationResponse) -> None:
        super().__init__(str(response))
        self.response = response

    def to_result_string(self) -> str:
        return self.response.to_result_string()
