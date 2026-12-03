from dataclasses import dataclass
from typing import Literal
import numpy as np
import numpy.typing as npt

"""
volume_fraction
orientation
inclusion_shape
"""


def volume_fraction(vf_array: list[tuple[float, float]]):
    """Creates dictionary from given list of list

    Args:
        arr (list[list[np.float64]]): list of tuple [fiber vf, void vf]
    """

    result: list[dict[str, float]] = []
    for combo in vf_array:

        if sum(combo) >= 1:
            continue

        else:

            result.append(
                {
                    "matrix": round(1 - sum(combo), 2),
                    "fiber": combo[0],
                    "void": combo[1],
                }
            )

    return result


def orientation(
    orientation_array: list[tuple[float, float, float, float, float, float]],
):
    result: list[dict[str, float]] = []
    for combo in orientation_array:
        if sum(combo) > 1:
            continue

        else:
            result.append(
                {
                    "11": combo[0],
                    "22": combo[1],
                    "33": combo[2],
                    "12": combo[3],
                    "13": combo[4],
                    "23": combo[5],
                }
            )

    return result


"""
inclusion_shape = spherocylinder
aspect_ratio = 1.675000000000000e+01
phase_definition = by_size_and_diameter
inclusion_diameter = 4.000000000000000e-03
inclusion_size = 6.700000000000000e-02

inclusion_shape = ellipsoid
aspect_ratio = 3.000000000000000e+00
phase_definition = by_size_and_ar
inclusion_size = 4.000000000000000e-02
"""


def ellipsoid(params: list[tuple[float, float]]):

    return {"aspect_ratio": params[0], "size": params[1]}


def spherocylinder(params: tuple[float, float, float]):

    return {"aspect ratio": params[0], "diameter": params[1], "size": params[2]}


morphology_func = {"ellipsoid": ellipsoid, "spherocylinder": ellipsoid}


def morphology(params: list[tuple[str, list[float]]]):
    result: list[dict[str, float | str]] = []
    for param in params:
        try:
            result.append(
                {"morphology_type": param[0]}.update(
                    morphology_func[param[0]](param[1:])
                )
            )

        except:
            continue


if __name__ == "__main__":
    print(volume_fraction([(0.5, 0.4), (0.2, 0.1), (0.2, 0.8), (1, 1)]))
