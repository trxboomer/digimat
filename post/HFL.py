import numpy as np
import numpy.typing as npt
from digimat_scripts.post import fil_results as fil
from digimat_scripts.dataio.digimat.rve_size import get_dimensions
import os
import tqdm


def calculate_tc(
    path: str, job_name: str, rve_size: np.ndarray, rve_volume: np.float64
):
    hfl_directions = [
        list(range(0, 12, 3)),
        list(range(1, 12, 3)),
        list(range(2, 12, 3)),
    ]

    full_tc_tensor: list[list[np.float64]] = []
    for direction in ["x", "y", "z"]:
        job_hfl = np.load(
            f"{path}//{job_name}-{direction}-hfl.npy",
            allow_pickle=True,
        )
        job_evol = np.load(
            f"{path}//{job_name}-{direction}-evol.npy",
            allow_pickle=True,
        )

        job_orientation = np.load(
            f"{path}//{job_name}-{direction}-orientation.npy",
            allow_pickle=True,
        )

        element_direction_matrix = np.array(
            [
                fil.get_transform_matrix(np.array(coords[1:4]), np.array(coords[4:]))
                for coords in job_orientation
            ]
        )

        new_hfl: list[np.ndarray] = []
        hfl_idx = 0
        orientation_idx = 0
        while hfl_idx < len(job_hfl):
            row = job_hfl[hfl_idx]

            temp_hfl: list[np.float64] = []
            if orientation_idx < len(element_direction_matrix):
                for x in range(2, 17, 4):
                    coords = row[x : x + 3]
                    temp_hfl.extend(
                        np.dot(element_direction_matrix[orientation_idx], coords)
                    )

                orientation_idx += 1
            else:
                for x in range(2, 17, 4):
                    coords = row[x : x + 3]
                    temp_hfl.extend(coords)

            new_hfl.append(np.array(temp_hfl))
            hfl_idx += 1

        hfl_global = np.array(new_hfl)

        del new_hfl

        thermal_conductivity: list[np.float64] = []
        rve_vol = max(np.sum(job_evol[:, 1]), rve_size[0] * rve_size[1] * rve_size[2])
        # rve_vol = np.sum(job_evol[:, 1])
        print(rve_vol)

        for directions, dimension in zip(hfl_directions, rve_size):
            print(dimension)
            temp_gradient = 144 / dimension
            element_heat_flux = np.array(
                [np.sum(x * 0.25) for x in hfl_global[:, directions]]
            )
            heat_flux_sum = np.sum(
                [a * b for a, b in zip(job_evol[:, 1], element_heat_flux)]
            )
            # Multiply to go from mm to m
            thermal_conductivity.append(-heat_flux_sum / rve_vol / temp_gradient * 1000)

        full_tc_tensor.append(thermal_conductivity)
    return (job_name, np.array(full_tc_tensor))


def calculate_thermal_conductivity(path: str):

    fil.batched_parse_save(path)
    job_names = np.unique(
        [f.split("-")[0] for f in os.listdir(path) if f.endswith(".fil")]
    )
    print(job_names)

    all_tc: list[tuple[str, np.ndarray]] = []
    rve_size, rve_volume = get_dimensions(path)

    print(rve_size)
    for job in tqdm.tqdm(job_names):
        all_tc.append(calculate_tc(path, job, rve_size, rve_volume))

    np.save(f"{path}//tc_tensor", np.array(all_tc, dtype=object))


if __name__ == "__main__":
    calculate_thermal_conductivity(
        r"K:\COMET\Students\Zhou_Harry\abaqus\working\FPM14-nolayers_V3\output"
    )
# python -m digimat_scripts.post.HFL
# run from Documents folder
