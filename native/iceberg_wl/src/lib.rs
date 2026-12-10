use std::io::Write;

use blake2b_simd::Params;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

const MAX_ATOMS: usize = u128::BITS as usize;
const HASH_BYTES: usize = 32;
const HEX_BYTES: usize = 2 * HASH_BYTES;

#[derive(Clone, Copy)]
struct Label {
    bytes: [u8; HEX_BYTES],
    len: usize,
}

impl Label {
    fn new(value: &[u8]) -> Self {
        let mut bytes = [0; HEX_BYTES];
        bytes[..value.len()].copy_from_slice(value);
        Self {
            bytes,
            len: value.len(),
        }
    }

    fn as_bytes(&self) -> &[u8] {
        &self.bytes[..self.len]
    }
}

struct Bond {
    neighbor: usize,
    prefix: [u8; 2],
}

#[pyclass(frozen, module = "ms_pred_wl")]
struct WlGraph {
    initial_labels: Vec<Label>,
    bonds: Vec<Vec<Bond>>,
}

#[pymethods]
impl WlGraph {
    #[new]
    fn new(
        atom_symbols: Vec<String>,
        bonded_atoms: Vec<Vec<usize>>,
        bonded_types: Vec<Vec<u8>>,
    ) -> PyResult<Self> {
        let num_atoms = atom_symbols.len();
        if num_atoms > MAX_ATOMS
            || bonded_atoms.len() != num_atoms
            || bonded_types.len() != num_atoms
        {
            return Err(PyValueError::new_err("invalid atom and bond counts"));
        }

        let mut initial_labels = Vec::with_capacity(num_atoms);
        for symbol in atom_symbols {
            let symbol = symbol.as_bytes();
            if symbol.is_empty()
                || symbol.len() > HEX_BYTES
                || !(symbol == b"*" || symbol.iter().all(u8::is_ascii_alphanumeric))
            {
                return Err(PyValueError::new_err("invalid atom symbol"));
            }
            initial_labels.push(Label::new(symbol));
        }

        let mut bonds = Vec::with_capacity(num_atoms);
        for (neighbors, types) in bonded_atoms.into_iter().zip(bonded_types) {
            if neighbors.len() != types.len() {
                return Err(PyValueError::new_err("mismatched bond indices and types"));
            }
            let mut atom_bonds = Vec::with_capacity(neighbors.len());
            for (neighbor, bond_type) in neighbors.into_iter().zip(types) {
                if neighbor >= num_atoms || bond_type > 9 {
                    return Err(PyValueError::new_err("invalid bond index or type"));
                }
                atom_bonds.push(Bond {
                    neighbor,
                    prefix: [b'0' + bond_type, b'_'],
                });
            }
            // Filtering these sorted bonds by the mask preserves the order of
            // the Python strings formed from bond type and atom label.
            atom_bonds.sort_unstable_by(|left, right| {
                left.prefix.cmp(&right.prefix).then_with(|| {
                    initial_labels[left.neighbor]
                        .as_bytes()
                        .cmp(initial_labels[right.neighbor].as_bytes())
                })
            });
            bonds.push(atom_bonds);
        }

        Ok(Self {
            initial_labels,
            bonds,
        })
    }

    fn wl_hash(&self, mask: u128) -> PyResult<String> {
        let num_atoms = self.initial_labels.len();
        if num_atoms < MAX_ATOMS && mask >> num_atoms != 0 {
            return Err(PyValueError::new_err(
                "fragment mask contains unknown atoms",
            ));
        }

        let mut params = Params::new();
        params.hash_length(HASH_BYTES);
        let mut labels = self.initial_labels.clone();
        let mut message = Vec::with_capacity(num_atoms * (HEX_BYTES + 10) + 2);
        let mut remaining = mask;
        // Python assigns the updated labels to `cur_hash` and leaves the list
        // `cur_hashes` unchanged, so later iterations repeat the first round.
        while remaining != 0 {
            let atom = remaining.trailing_zeros() as usize;
            remaining &= remaining - 1;
            message.clear();
            message.extend_from_slice(self.initial_labels[atom].as_bytes());
            for bond in &self.bonds[atom] {
                if mask & (1 << bond.neighbor) != 0 {
                    message.extend_from_slice(&bond.prefix);
                    message.extend_from_slice(self.initial_labels[bond.neighbor].as_bytes());
                }
            }
            labels[atom] = Label::new(params.hash(&message).to_hex().as_bytes());
        }

        serialize_label_counts(&labels, &mut message);
        Ok(params.hash(&message).to_hex().to_string())
    }
}

// Match Python's str(tuple(sorted(Counter(labels).items()))).
fn serialize_label_counts(labels: &[Label], message: &mut Vec<u8>) {
    let mut labels: Vec<_> = labels.iter().map(Label::as_bytes).collect();
    labels.sort_unstable();
    message.clear();
    message.push(b'(');
    let mut start = 0;
    while start < labels.len() {
        let label = labels[start];
        let mut end = start + 1;
        while end < labels.len() && labels[end] == label {
            end += 1;
        }
        if start != 0 {
            message.extend_from_slice(b", ");
        }
        message.extend_from_slice(b"('");
        message.extend_from_slice(label);
        write!(message, "', {})", end - start).expect("writing to a Vec cannot fail");
        if start == 0 && end == labels.len() {
            message.push(b',');
        }
        start = end;
    }
    message.push(b')');
}

#[pymodule]
fn ms_pred_wl(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<WlGraph>()
}
